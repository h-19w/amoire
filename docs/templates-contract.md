# Template contract — what each template expects

Everything under `templates/` is written. This page says what the Flask
application must pass in when it renders each one, and which route names the
templates call. Follow these names exactly: Jinja fails **silently** on a
missing variable, so a mismatch shows up as an empty page, not an error.

---

## Globals (available in every template)

| Name | Type | Provided by |
|---|---|---|
| `current_user()` | function → dict `{user_id, public_id, username, email, role}` or `None` | application |
| `csrf_token()` | function → `str` | application |
| `get_flashed_messages(with_categories=true)` | function | Flask |
| `url_for(...)` | function | Flask |

---

## Route names the templates link to

The templates call these endpoint names. The routes must exist with these
names, or every link breaks with a `BuildError`.

| Endpoint | URL | Arguments |
|---|---|---|
| `dashboard` | `/` | — |
| `login` | `/login` | — |
| `register` | `/register` | — |
| `logout` | `/logout` | — (POST only) |
| `table_list` | `/t/<table_name>` | `table_name` |
| `item_new` | `/items/new` | — |
| `item_edit` | `/items/<public_id>/edit` | `public_id` |
| `item_delete` | `/items/<public_id>/delete` | `public_id` (POST) |
| `outfit_new` | `/outfits/new` | — |
| `outfit_edit` | `/outfits/<public_id>/edit` | `public_id` |
| `outfit_delete` | `/outfits/<public_id>/delete` | `public_id` (POST) |
| `wear_new` | `/wear/new` | — |
| `wear_quick` | `/wear/quick/<outfit_public_id>` | `outfit_public_id` (POST) |
| `wear_delete` | `/wear/<public_id>/delete` | `public_id` (POST) |
| `category_edit` | `/categories/<name>/edit` | `name` |
| `outfit_item_new` | `/outfit-items/new` | — |
| `outfit_item_edit` | `/outfit-items/<outfit_public_id>/<item_public_id>/edit` | both |
| `profile` | `/profile` | — |
| `media` | `/media/<public_id>` | `public_id` |
| `report_wear` | `/reports/wear` | — |
| `report_outfits` | `/reports/outfits` | — |

`table_list` takes `?q=` for the search box and, on the clothing list, the
optional filters `?season=`, `?colour=`, `?style=`.

---

## 1. `base.html`

No variables of its own. Every other template extends it and fills
`{% block content %}`.

## 2. `landing.html` — visitor state of the main form page

No variables. Rendered by `dashboard` when `current_user()` is `None`.

## 3. `login.html` / `register.html`

No variables. `register.html` expects the same field names the route reads:
`username`, `email`, `password`, `csrf_token`.

## 4. `dashboard.html`

Rendered by `dashboard` when a user is signed in.

| Variable | Type | Meaning |
|---|---|---|
| `kpi` | dict | `total_items`, `worn_items`, `cost_per_wear`, `total_wears` |
| `util` | int | percentage of items worn at least once, `0..100` |
| `dormant` | list | rows with `public_id`, `name`, `image_path`, `last_worn`, `days_idle` |
| `recent` | list | rows with `worn_date`, `outfit`, `public_id` — newest first, max 5 |
| `most_worn` | list | rows with `name`, `wear_count`, `public_id` — max 5 |
| `closet` | list | rows with `public_id`, `name`, `image_path` — max 8 |
| `outfit_today` | dict or `None` | `public_id`, `name`, `occasion`, `pieces`, `times_worn` |

> `kpi.total_items` **must not** be called `kpi.items`: in Jinja a dict's
> `.items` resolves to the built-in method, not the key, and the page prints
> `<built-in method items of dict object …>`.

## 5. `list.html` — the continuous form for every table

| Variable | Type | Meaning |
|---|---|---|
| `meta` | dict | see below |
| `rows` | list of dicts | one dict per record |
| `table_name` | str | e.g. `clothing_item` |
| `q` | str | current search term, `""` when empty |

`meta` is the per-table configuration:

| Key | Type | Meaning |
|---|---|---|
| `title` | str | page heading |
| `columns` | list of `(key, label)` | table columns, in order |
| `view` | `'grid'` or `'table'` | clothing uses grid, the rest use table |
| `new_route` | str or `None` | endpoint for the **+ Add** button |
| `edit_route` | str or `None` | endpoint taking `public_id` |
| `delete_route` | str or `None` | endpoint taking `public_id`, POST |
| `filters` | list or absent | see below |

`filters` is optional and only the clothing list uses it:

```python
"filters": [
    {"name": "season", "label": "season", "options": ["Spring", "Summer", "Autumn", "Winter", "All"]},
    {"name": "colour", "label": "colour", "options": ["Black", "White", "Navy", ...]},
    {"name": "style",  "label": "style",  "options": ["Casual", "Formal", "Smart casual"]},
]
```

Each row dict needs the keys named in `columns`, plus `public_id` when an
edit or delete route is set. In grid mode it also needs `image_path`
(only used to decide whether to show a tile), `colour`, `season`,
`wear_count`.

## 6. `item_form.html` — clothing item record

| Variable | Type | Meaning |
|---|---|---|
| `item` | dict or `None` | `None` on create, otherwise the row **including** `category_id`, `public_id`, `image_path` |
| `categories` | list | `category_id`, `name` |
| `seasons` | list of str | `["Spring","Summer","Autumn","Winter","All"]` |
| `errors` | list of str | empty list on a clean GET |
| `form` | `request.form` | so previously typed values come back |

The form posts `multipart/form-data` with `name`, `category_id`, `colour`,
`season`, `style`, `tags`, `price`, `image`, `csrf_token`.

## 7. `outfit_form.html` — outfit with its pieces

| Variable | Type | Meaning |
|---|---|---|
| `outfit` | dict or `None` | `None` on create |
| `items` | list | the **current user's** clothing items: `public_id`, `name`, `image_path` |
| `selected` | set/list of str | `public_id`s already in this outfit |
| `errors` | list | — |
| `form` | `request.form` | — |

The form posts `name`, `occasion`, repeated `items` (checkbox values), `csrf_token`.

## 8. `wear_form.html` — logging one wear

| Variable | Type | Meaning |
|---|---|---|
| `outfits` | list | `public_id`, `name` — the current user's outfits |
| `today` | str | `YYYY-MM-DD`, used for `max=` on the date input |
| `errors`, `form` | — | — |

## 9. `category_form.html` — category record (admin only)

| Variable | Type | Meaning |
|---|---|---|
| `category` | dict or `None` | `name`, `kind` |
| `kinds` | list of str | `["top","bottom","dress","outerwear","shoes","accessory"]` |
| `errors`, `form` | — | — |

## 10. `outfit_item_form.html` — the many-to-many link

| Variable | Type | Meaning |
|---|---|---|
| `link` | dict or `None` | `outfit_public_id`, `item_public_id` when editing |
| `outfits` | list | `public_id`, `name` |
| `items` | list | `public_id`, `name` |
| `errors`, `form` | — | — |

## 11. `profile_form.html` — the user's own account record

| Variable | Type | Meaning |
|---|---|---|
| `profile` | dict | `username`, `email`, `role`, `created_at` |
| `errors`, `form` | — | — |

Password fields are optional: an empty value means "leave unchanged".

## 12. `report_wear.html`

| Variable | Type | Meaning |
|---|---|---|
| `rows` | list | `name`, `category_name`, `colour`, `season`, `wear_count`, `cost_per_wear`, `last_worn` — sorted by `wear_count` DESC |
| `summary` | dict | `total_items`, `worn_items`, `never_worn` |
| `generated` | str | human-readable timestamp |

## 13. `report_outfits.html`

| Variable | Type | Meaning |
|---|---|---|
| `outfits` | list | `public_id`, `name`, `occasion`, `times_worn` |
| `by_outfit` | dict | `outfit public_id` → list of pieces, each with `item_name`, `item_public_id`, `category_name`, `colour` |
| `generated` | str | timestamp |

## 14. `404.html` / `400.html`

`400.html` takes `message` (str). `404.html` takes nothing.

---

## Rules that come from the security section

These are not style opinions; violating them breaks requirement 17.

1. **Never pass a raw `image_path` to the templates as a URL.** Images are
   rendered as `url_for('media', public_id=...)`. The `/media` route checks
   ownership before serving.
2. **Every delete and every state change is a `POST` form** that includes
   `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">`.
   There is no `DELETE` link.
3. **The templates never send `user_id`, `role` or `wear_count`.** The routes
   must ignore them if they arrive.
4. **`current_user()` must return `None`, not raise**, when nobody is signed
   in — `base.html` calls it on every page including the login page.
