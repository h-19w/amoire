# Amoire: A Wardrobe Planner 

A multi-user web application where each person uploads photos of their clothes, classifies them (category, colour, season, style, tags), combines items into outfits, and logs which outfit they wore on which day. The app then reports how often each item is worn.

In Fufillment of CPS 3740 as a Final Project 


Built with Python (Flask) and MySQL.


Collaborators:
- Kirschy
- Ray
- Hadassah 
- Bacy



### Features:
Secure registration and login (hashed passwords, lockout after repeated failures, CSRF protection)
Clothing items with photo upload, category, colour, season, style and tags
Search and filter by name, colour, season, style and tags
Outfit builder (many-to-many link between outfits and clothing items)
Wear log that updates each item's wear count through a database trigger
Wear-frequency statistics, plus a cursor-based check for items not worn recently
Two printable reports: wear frequency, and outfits with their pieces
A list view (continuous form) and a record view (single form) for every table
Each user can only ever see and change their own data


### Database:

Six tables: USER, CATEGORY, CLOTHING_ITEM, OUTFIT, OUTFIT_ITEM, WEAR_HISTORY.

📌 Object: Purpose
Trigger: After a row is added to WEAR_HISTORY, adds 1 to wear_count for every item in that outfit
Cursor:(stored procedure) Loops through a user's items and flags those not worn for 90 days or more.
View:(v_item_wear_stats)Clothing items joined with their categories and wear information
View: (v_outfit_details) Outfits joined with their pieces

NOTE: Every view exposes user_id. Any application query that reads a view must filter on the logged-in user's ID.
