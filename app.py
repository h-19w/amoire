"""Amoire digital wardrobe planner."""
import os
import re
import secrets
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps
from pathlib import Path

import pymysql
from dotenv import load_dotenv
from flask import (Flask, abort, flash, redirect, render_template, request,
                   send_from_directory, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / '.env')
app = Flask(__name__)
app.config.update(SECRET_KEY=os.getenv('SECRET_KEY', 'dev-only-change-me'), MAX_CONTENT_LENGTH=5 * 1024 * 1024)
UPLOAD_DIR = ROOT / 'uploads'
UPLOAD_DIR.mkdir(exist_ok=True)
ALLOWED = {'jpg', 'jpeg', 'png', 'webp'}
SEASONS = ('Spring', 'Summer', 'Autumn', 'Winter', 'All season')

def db():
    return pymysql.connect(host=os.getenv('DB_HOST', '127.0.0.1'), port=int(os.getenv('DB_PORT', '3306')),
        user=os.getenv('DB_USER', 'root'), password=os.getenv('DB_PASSWORD', ''),
        database=os.getenv('DB_NAME', 'amoire'), charset='utf8mb4', cursorclass=pymysql.cursors.DictCursor,
        autocommit=False)

def query(sql, args=(), one=False):
    conn = db()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchone() if one else cur.fetchall()
    finally: conn.close()

def execute(sql, args=(), many=False):
    conn = db()
    try:
        with conn.cursor() as cur:
            cur.executemany(sql, args) if many else cur.execute(sql, args)
            result = cur.lastrowid
        conn.commit(); return result
    except Exception:
        conn.rollback(); raise
    finally: conn.close()

def current_user():
    return query('SELECT user_id, username, email FROM USER WHERE user_id=%s', (session['user_id'],), True) if session.get('user_id') else None
app.jinja_env.globals['current_user'] = current_user

def csrf_token():
    if 'csrf' not in session: session['csrf'] = secrets.token_urlsafe(32)
    return session['csrf']
app.jinja_env.globals['csrf_token'] = csrf_token

@app.before_request
def security():
    if request.method == 'POST' and request.form.get('csrf_token') != session.get('csrf'):
        abort(400, description='The form expired or its security token was missing. Please try again.')

def login_required(fn):
    @wraps(fn)
    def wrapped(*a, **kw):
        if not session.get('user_id'): return redirect(url_for('login'))
        return fn(*a, **kw)
    return wrapped

def uid(): return session['user_id']
def get_owned(table, public_id):
    row = query(f'SELECT * FROM {table} WHERE public_id=%s AND user_id=%s', (public_id, uid()), True)
    if not row: abort(404)
    return row

@app.route('/')
def index(): return redirect(url_for('dashboard') if session.get('user_id') else url_for('login'))

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        name=request.form.get('username','').strip(); email=request.form.get('email','').strip().lower(); password=request.form.get('password','')
        if not re.fullmatch(r'[A-Za-z0-9_]{3,50}', name): flash('Username must be 3–50 letters, digits or underscores.', 'error')
        elif len(password)<10: flash('Password must be at least 10 characters.', 'error')
        elif not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email): flash('Enter a valid email address.', 'error')
        elif query('SELECT user_id FROM USER WHERE username=%s OR email=%s',(name,email),True): flash('That username or email is already registered.', 'error')
        else:
            execute('INSERT INTO USER(username,email,password_hash) VALUES(%s,%s,%s)',(name,email,generate_password_hash(password)))
            flash('Account created. Please sign in.', 'success'); return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        name=request.form.get('username','').strip()
        user=query('SELECT * FROM USER WHERE username=%s',(name,),True)
        if not user or user['locked_until'] and user['locked_until'] > datetime.now():
            flash('Invalid credentials or account temporarily locked.', 'error')
        elif check_password_hash(user['password_hash'],request.form.get('password','')):
            execute('UPDATE USER SET failed_attempts=0,locked_until=NULL WHERE user_id=%s',(user['user_id'],))
            session.clear(); session['user_id']=user['user_id']; csrf_token(); return redirect(url_for('dashboard'))
        else:
            attempts=user['failed_attempts']+1
            execute('UPDATE USER SET failed_attempts=%s,locked_until=%s WHERE user_id=%s',(attempts,datetime.now()+timedelta(minutes=15) if attempts>=5 else None,user['user_id']))
            flash('Invalid credentials. After five failed attempts the account is locked until an administrator clears it.', 'error')
    return render_template('landing.html')

@app.post('/logout')
def logout(): session.clear(); return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    kpi=query('SELECT COUNT(*) total_items, SUM(wear_count>0) worn_items, COALESCE(SUM(wear_count),0) total_wears, AVG(CASE WHEN wear_count>0 THEN price/wear_count END) cost_per_wear FROM CLOTHING_ITEM WHERE user_id=%s',(uid(),),True)
    kpi={k:(v or 0) for k,v in kpi.items()}; util=round(100*kpi['worn_items']/kpi['total_items']) if kpi['total_items'] else 0
    dormant=query('CALL sp_flag_unworn_items(%s)',(uid(),))
    outfit_today=query('SELECT o.public_id,o.name,o.occasion,COUNT(oi.item_id) pieces,COUNT(DISTINCT wh.history_id) times_worn FROM OUTFIT o LEFT JOIN OUTFIT_ITEM oi ON oi.outfit_id=o.outfit_id LEFT JOIN WEAR_HISTORY wh ON wh.outfit_id=o.outfit_id WHERE o.user_id=%s GROUP BY o.outfit_id ORDER BY times_worn DESC,o.name LIMIT 1',(uid(),),True)
    recent=query('SELECT wh.worn_date,o.name outfit FROM WEAR_HISTORY wh JOIN OUTFIT o ON o.outfit_id=wh.outfit_id WHERE wh.user_id=%s ORDER BY wh.worn_date DESC,wh.history_id DESC LIMIT 6',(uid(),))
    most_worn=query('SELECT name,wear_count FROM CLOTHING_ITEM WHERE user_id=%s AND wear_count>0 ORDER BY wear_count DESC LIMIT 5',(uid(),))
    closet=query('SELECT public_id,name FROM CLOTHING_ITEM WHERE user_id=%s ORDER BY created_at DESC LIMIT 8',(uid(),))
    return render_template('dashboard.html',kpi=kpi,util=util,dormant=dormant,outfit_today=outfit_today,recent=recent,most_worn=most_worn,closet=closet)

@app.route('/items/new',methods=['GET','POST'])
@login_required
def item_new(): return item_form()
@app.route('/items/<public_id>/edit',methods=['GET','POST'])
@login_required
def item_edit(public_id): return item_form(get_owned('CLOTHING_ITEM',public_id))

def item_form(item=None):
    categories=query('SELECT category_id,name FROM CATEGORY ORDER BY name'); form=request.form if request.method=='POST' else {}; errors=[]
    if request.method=='POST':
        name=form.get('name','').strip(); cat=form.get('category_id',''); colour=form.get('colour','').strip(); season=form.get('season','')
        try: price=Decimal(form.get('price',''))
        except InvalidOperation: price=-1
        if not name or len(name)>80: errors.append('Name is required and must be at most 80 characters.')
        if not any(str(c['category_id'])==cat for c in categories): errors.append('Choose a valid category.')
        if not colour or len(colour)>30: errors.append('Colour is required (up to 30 characters).')
        if season not in SEASONS: errors.append('Choose a valid season.')
        if price<0: errors.append('Enter a valid non-negative price.')
        image=request.files.get('image'); filename=item['image_filename'] if item else None
        if image and image.filename:
            ext=Path(secure_filename(image.filename)).suffix.lower().lstrip('.')
            if ext not in ALLOWED: errors.append('Image must be JPG, PNG or WebP.')
            else: filename=f'{uuid.uuid4().hex}.{ext}'
        elif not item: errors.append('Choose a photo.')
        if not errors:
            vals=(name,int(cat),colour,str(price),season,form.get('style','').strip() or None,form.get('tags','').strip() or None,filename)
            if item:
                execute('UPDATE CLOTHING_ITEM SET name=%s,category_id=%s,colour=%s,price=%s,season=%s,style=%s,tags=%s,image_filename=%s WHERE public_id=%s AND user_id=%s',vals+(item['public_id'],uid()))
                if image and image.filename: image.save(UPLOAD_DIR/filename)
            else:
                execute('INSERT INTO CLOTHING_ITEM(public_id,user_id,name,category_id,colour,price,season,style,tags,image_filename) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(uuid.uuid4().hex,uid())+vals)
                image.save(UPLOAD_DIR/filename)
            flash('Clothing item saved.','success'); return redirect(url_for('table_list',table_name='clothing_item'))
    return render_template('item_form.html',item=item,categories=categories,seasons=SEASONS,errors=errors,form=form)

def table_meta(name):
    meta={
      'clothing_item':dict(title='Your closet',view='grid',new_route='item_new',edit_route='item_edit',delete_route='item_delete',columns=[]),
      'outfit':dict(title='Outfits',view='table',new_route='outfit_new',edit_route='outfit_edit',delete_route='outfit_delete',columns=[('name','Name'),('occasion','Occasion'),('pieces','Pieces'),('times_worn','Times worn')]),
      'wear_history':dict(title='Wear history',view='table',new_route='wear_new',edit_route=None,delete_route='wear_delete',columns=[('worn_date','Date'),('outfit_name','Outfit'),('notes','Notes')]),
      'category':dict(title='Categories',view='table',new_route=None,edit_route=None,delete_route=None,columns=[('name','Category'),('description','Description')])}
    return meta.get(name)

@app.route('/tables/<table_name>')
@login_required
def table_list(table_name):
    meta=table_meta(table_name)
    if not meta: abort(404)
    q=request.args.get('q','').strip(); like=f'%{q}%'
    if table_name=='clothing_item':
        sql='SELECT * FROM CLOTHING_ITEM WHERE user_id=%s'; args=[uid()]
        if q: sql+=' AND (name LIKE %s OR colour LIKE %s OR season LIKE %s OR style LIKE %s OR tags LIKE %s)'; args += [like]*5
        rows=query(sql+' ORDER BY created_at DESC',args)
    elif table_name=='outfit':
        rows=query('SELECT o.public_id,o.name,o.occasion,(SELECT COUNT(*) FROM OUTFIT_ITEM oi WHERE oi.outfit_id=o.outfit_id) pieces,(SELECT COUNT(*) FROM WEAR_HISTORY wh WHERE wh.outfit_id=o.outfit_id) times_worn FROM OUTFIT o WHERE o.user_id=%s AND (%s="" OR o.name LIKE %s OR o.occasion LIKE %s) ORDER BY o.name',(uid(),q,like,like))
    elif table_name=='wear_history': rows=query('SELECT wh.public_id,wh.worn_date,wh.notes,o.name outfit_name FROM WEAR_HISTORY wh JOIN OUTFIT o ON o.outfit_id=wh.outfit_id WHERE wh.user_id=%s AND (%s="" OR o.name LIKE %s OR wh.notes LIKE %s) ORDER BY wh.worn_date DESC',(uid(),q,like,like))
    else: rows=query('SELECT category_id,name,description FROM CATEGORY WHERE %s="" OR name LIKE %s ORDER BY name',(q,like))
    return render_template('list.html',meta=meta,rows=rows,q=q,table_name=table_name)

@app.route('/outfits/new',methods=['GET','POST'])
@login_required
def outfit_new(): return outfit_form()
@app.route('/outfits/<public_id>/edit',methods=['GET','POST'])
@login_required
def outfit_edit(public_id): return outfit_form(get_owned('OUTFIT',public_id))
def outfit_form(outfit=None):
    items=query('SELECT public_id,name,image_filename FROM CLOTHING_ITEM WHERE user_id=%s ORDER BY name',(uid(),)); selected=[]; errors=[]; form=request.form
    if outfit: selected=[r['public_id'] for r in query('SELECT ci.public_id FROM OUTFIT_ITEM oi JOIN CLOTHING_ITEM ci ON ci.item_id=oi.item_id WHERE oi.outfit_id=%s',(outfit['outfit_id'],))]
    if request.method=='POST':
        selected=form.getlist('items'); name=form.get('name','').strip()
        owned={r['public_id'] for r in items}
        if not name or len(name)>80: errors.append('Enter an outfit name (up to 80 characters).')
        if not selected: errors.append('Choose at least one clothing item.')
        if any(x not in owned for x in selected): errors.append('One or more items are invalid.')
        if not errors:
            if outfit:
                execute('UPDATE OUTFIT SET name=%s,occasion=%s WHERE outfit_id=%s AND user_id=%s',(name,form.get('occasion','').strip() or None,outfit['outfit_id'],uid())); execute('DELETE FROM OUTFIT_ITEM WHERE outfit_id=%s',(outfit['outfit_id'],)); oid=outfit['outfit_id']
            else: oid=execute('INSERT INTO OUTFIT(public_id,user_id,name,occasion) VALUES(%s,%s,%s,%s)',(uuid.uuid4().hex,uid(),name,form.get('occasion','').strip() or None))
            for p in selected:
                execute('INSERT INTO OUTFIT_ITEM(outfit_id,item_id) SELECT %s,item_id FROM CLOTHING_ITEM WHERE user_id=%s AND public_id=%s',(oid,uid(),p))
            flash('Outfit saved.','success'); return redirect(url_for('table_list',table_name='outfit'))
    return render_template('outfit_form.html',outfit=outfit,items=items,selected=selected,errors=errors,form=form)

@app.route('/wear/new',methods=['GET','POST'])
@login_required
def wear_new():
    outfits=query('SELECT public_id,name FROM OUTFIT WHERE user_id=%s ORDER BY name',(uid(),)); errors=[]; form=request.form; today=date.today().isoformat()
    if request.method=='POST':
        try: worn=date.fromisoformat(form.get('worn_date',''))
        except ValueError: worn=None
        outfit=query('SELECT outfit_id FROM OUTFIT WHERE public_id=%s AND user_id=%s',(form.get('outfit_id'),uid()),True)
        if not outfit: errors.append('Choose one of your outfits.')
        if not worn or worn>date.today(): errors.append('Choose a valid date that is not in the future.')
        if not errors:
            execute('INSERT INTO WEAR_HISTORY(public_id,user_id,outfit_id,worn_date,notes) VALUES(%s,%s,%s,%s,%s)',(uuid.uuid4().hex,uid(),outfit['outfit_id'],worn,form.get('notes','').strip() or None))
            flash('Wear record saved.','success'); return redirect(url_for('table_list',table_name='wear_history'))
    return render_template('wear_form.html',outfits=outfits,errors=errors,form=form,today=today)

@app.post('/wear/quick/<outfit_public_id>')
@login_required
def wear_quick(outfit_public_id):
    outfit=query('SELECT outfit_id FROM OUTFIT WHERE public_id=%s AND user_id=%s',(outfit_public_id,uid()),True)
    if not outfit: abort(404)
    execute('INSERT INTO WEAR_HISTORY(public_id,user_id,outfit_id,worn_date) VALUES(%s,%s,%s,CURDATE())',(uuid.uuid4().hex,uid(),outfit['outfit_id']))
    flash('Today’s outfit logged.','success'); return redirect(url_for('dashboard'))

@app.post('/items/<public_id>/delete')
@login_required
def item_delete(public_id):
    item=get_owned('CLOTHING_ITEM',public_id); execute('DELETE FROM CLOTHING_ITEM WHERE item_id=%s AND user_id=%s',(item['item_id'],uid()))
    if item['image_filename']:
        try: (UPLOAD_DIR/item['image_filename']).unlink(missing_ok=True)
        except OSError: pass
    flash('Item deleted.','success'); return redirect(url_for('table_list',table_name='clothing_item'))
@app.post('/outfits/<public_id>/delete')
@login_required
def outfit_delete(public_id):
    item=get_owned('OUTFIT',public_id); execute('DELETE FROM OUTFIT WHERE outfit_id=%s AND user_id=%s',(item['outfit_id'],uid())); flash('Outfit deleted.','success'); return redirect(url_for('table_list',table_name='outfit'))
@app.post('/wear/<public_id>/delete')
@login_required
def wear_delete(public_id):
    get_owned('WEAR_HISTORY',public_id); execute('DELETE FROM WEAR_HISTORY WHERE public_id=%s AND user_id=%s',(public_id,uid())); flash('Wear record deleted.','success'); return redirect(url_for('table_list',table_name='wear_history'))

@app.get('/media/<public_id>')
@login_required
def media(public_id):
    row=query('SELECT image_filename FROM CLOTHING_ITEM WHERE public_id=%s AND user_id=%s',(public_id,uid()),True)
    if not row: abort(404)
    if row['image_filename'] and (UPLOAD_DIR/row['image_filename']).is_file(): return send_from_directory(UPLOAD_DIR,row['image_filename'])
    return send_from_directory(ROOT/'demo_images','item_01.jpg')

@app.route('/reports/wear')
@login_required
def report_wear():
    rows=query('SELECT * FROM v_item_wear_stats WHERE user_id=%s ORDER BY wear_count DESC,name',(uid(),))
    summary=query('SELECT COUNT(*) total_items,SUM(wear_count>0) worn_items,SUM(wear_count=0) never_worn FROM CLOTHING_ITEM WHERE user_id=%s',(uid(),),True)
    return render_template('report_wear.html',rows=rows,summary=summary,generated=datetime.now().strftime('%Y-%m-%d %H:%M'))
@app.route('/reports/outfits')
@login_required
def report_outfits():
    outfits=query('SELECT o.public_id,o.name,o.occasion,(SELECT COUNT(*) FROM WEAR_HISTORY wh WHERE wh.outfit_id=o.outfit_id) times_worn FROM OUTFIT o WHERE o.user_id=%s ORDER BY o.name',(uid(),))
    pieces=query('SELECT o.public_id outfit_public_id,ci.public_id item_public_id,ci.name item_name,c.name category_name,ci.colour FROM OUTFIT o JOIN OUTFIT_ITEM oi ON oi.outfit_id=o.outfit_id JOIN CLOTHING_ITEM ci ON ci.item_id=oi.item_id JOIN CATEGORY c ON c.category_id=ci.category_id WHERE o.user_id=%s ORDER BY o.name,ci.name',(uid(),))
    by_outfit={o['public_id']:[] for o in outfits}
    for p in pieces: by_outfit[p['outfit_public_id']].append(p)
    return render_template('report_outfits.html',outfits=outfits,by_outfit=by_outfit,generated=datetime.now().strftime('%Y-%m-%d %H:%M'))

@app.errorhandler(400)
def bad_request(e): return render_template('400.html',message=getattr(e,'description',None)),400
@app.errorhandler(404)
def not_found(e): return render_template('404.html'),404

if __name__=='__main__': app.run(debug=os.getenv('FLASK_DEBUG')=='1')
