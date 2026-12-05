-- =====================================================================
-- Amoire — demo wardrobe for the presentation screenshots
--
-- This file is ADDITIVE. It does not modify, delete or replace anything
-- in seed.sql. Member A's 24 sourced catalogue records and the three
-- demo accounts stay exactly as they are.
--
-- It adds:
--   * one extra account, demo_user_4 / DemoPass!2026
--   * four categories the catalogue did not have
--   * 12 items that point at real files in demo_images/
--   * 5 outfits and 15 wear records, so the trigger, the cursor and both
--     reports all have something to show
--
-- Why a separate account: the catalogue data has no images and no prices,
-- so it cannot carry the presentation. Adding the pictured wardrobe to its
-- own account keeps both data sets intact, and gives the IDOR tests a
-- second user with real data.
--
-- Run after: schema.sql -> views.sql -> routines.sql -> seed.sql
--   mysql -u <user> -p amoire < sql/seed_demo_wardrobe.sql
-- =====================================================================

USE amoire;

-- Re-runnable: removing the account cascades to its items, outfits,
-- outfit pieces and wear records.
DELETE FROM `user` WHERE username = 'demo_user_4';

-- ---------------------------------------------------------------------
-- Categories the catalogue did not contain
-- ---------------------------------------------------------------------
INSERT IGNORE INTO category (name, kind) VALUES
  ('Coats & Jackets', 'outerwear'),
  ('Trousers',        'bottom'),
  ('Sweaters',        'top'),
  ('Accessories',     'accessory');

SET @cat_coats  = (SELECT category_id FROM category WHERE name = 'Coats & Jackets');
SET @cat_shirts = (SELECT category_id FROM category WHERE name = 'Shirts');
SET @cat_tees   = (SELECT category_id FROM category WHERE name = 'Tshirts');
SET @cat_trous  = (SELECT category_id FROM category WHERE name = 'Trousers');
SET @cat_formal = (SELECT category_id FROM category WHERE name = 'Formal Shoes');
SET @cat_casual = (SELECT category_id FROM category WHERE name = 'Casual Shoes');
SET @cat_sweat  = (SELECT category_id FROM category WHERE name = 'Sweaters');
SET @cat_acc    = (SELECT category_id FROM category WHERE name = 'Accessories');

-- ---------------------------------------------------------------------
-- The demo account
-- ---------------------------------------------------------------------
INSERT INTO `user` (user_id, public_id, username, email, password_hash, role)
VALUES (4, UUID(), 'demo_user_4', 'demo4@example.com',
        '$argon2id$v=19$m=65536,t=3,p=4$a+2IM3Vsn90SR4x8lWR6/Q$kV5mrI3JGspoOYWCST4qHrxgK+RCZXpJWt13eYC/Qf0',
        'user');

-- ---------------------------------------------------------------------
-- Twelve items, each pointing at a real file in demo_images/
-- ---------------------------------------------------------------------
INSERT INTO clothing_item
  (item_id, public_id, user_id, category_id, name, colour, season, style, tags, image_path, price)
VALUES
(101, UUID(), 4, @cat_coats,  'Charcoal Wool Coat',       'Charcoal', 'Winter', 'Formal',      'wool, coat, winter',   'demo_images/cut/item_01.webp', 189.00),
(102, UUID(), 4, @cat_shirts, 'White Boat-neck Top',      'White',    'All',    'Casual',      'top, cotton, basic',   'demo_images/cut/item_02.webp',  45.00),
(103, UUID(), 4, @cat_trous,  'Navy Wide-leg Trousers',   'Navy',     'All',    'Smart casual','trousers, wide leg',   'demo_images/cut/item_03.webp',  59.00),
(104, UUID(), 4, @cat_casual, 'Black Leather Sneakers',   'Black',    'All',    'Casual',      'shoes, leather',       'demo_images/cut/item_04.webp', 110.00),
(105, UUID(), 4, @cat_sweat,  'Olive Knit Sweater',       'Olive',    'Autumn', 'Casual',      'knit, sweater',        'demo_images/cut/item_05.webp',  78.00),
(106, UUID(), 4, @cat_shirts, 'Beige Linen Shirt',        'Beige',    'Summer', 'Casual',      'linen, shirt, summer', 'demo_images/cut/item_06.webp',  52.00),
(107, UUID(), 4, @cat_coats,  'Blue Denim Jacket',        'Blue',     'Spring', 'Casual',      'denim, jacket',        'demo_images/cut/item_07.webp',  95.00),
(108, UUID(), 4, @cat_acc,    'Grey Wool Scarf',          'Grey',     'Winter', 'Smart casual','scarf, wool, winter',  'demo_images/cut/item_08.webp',  32.00),
(109, UUID(), 4, @cat_acc,    'Cream Canvas Tote',        'Cream',    'All',    'Casual',      'bag, tote, everyday',  'demo_images/cut/item_09.webp',  64.00),
(110, UUID(), 4, @cat_formal, 'Brown Chelsea Boots',      'Brown',    'Autumn', 'Formal',      'boots, leather',       'demo_images/cut/item_10.webp', 145.00),
(111, UUID(), 4, @cat_acc,    'Black Silk Scarf',         'Black',    'All',    'Formal',      'scarf, silk',          'demo_images/cut/item_11.webp',  38.00),
(112, UUID(), 4, @cat_trous,  'Cream Wide-leg Trousers',  'Cream',    'Summer', 'Formal',      'trousers, tailored',   'demo_images/cut/item_12.webp',  88.00);

-- ---------------------------------------------------------------------
-- Five outfits
-- ---------------------------------------------------------------------
INSERT INTO outfit (outfit_id, public_id, user_id, name, occasion) VALUES
(101, UUID(), 4, 'Office Neutral', 'Work'),
(102, UUID(), 4, 'Weekend Casual', 'Weekend'),
(103, UUID(), 4, 'Cold Mornings',  'Work'),
(104, UUID(), 4, 'Summer Lunch',   'Going out'),
(105, UUID(), 4, 'Boots Day',      'Weekend');

INSERT INTO outfit_item (outfit_id, item_id) VALUES
(101, 101), (101, 102), (101, 103), (101, 104),
(102, 102), (102, 107), (102, 103), (102, 104),
(103, 101), (103, 105), (103, 103), (103, 104),
(104, 106), (104, 103), (104, 109),
(105, 101), (105, 105), (105, 103), (105, 110);

-- ---------------------------------------------------------------------
-- Wear history. trg_wear_after_insert raises wear_count for every piece,
-- so wear_count is never written by hand.
--
-- Expected result:
--   101 -> 9   105 -> 3   109 -> 1
--   102 -> 9   106 -> 1   110 -> 1   (last worn 121 days ago)
--   103 -> 13  107 -> 3   111 -> 0
--   104 -> 11  108 -> 0   112 -> 0
-- ---------------------------------------------------------------------
INSERT INTO wear_history (public_id, user_id, outfit_id, worn_date, notes) VALUES
(UUID(), 4, 101, '2026-11-02', 'Start of the week'),
(UUID(), 4, 101, '2026-11-09', NULL),
(UUID(), 4, 101, '2026-11-16', NULL),
(UUID(), 4, 101, '2026-11-23', 'Client meeting'),
(UUID(), 4, 101, '2026-11-26', NULL),
(UUID(), 4, 101, '2026-11-30', NULL),
(UUID(), 4, 102, '2026-11-07', 'Market'),
(UUID(), 4, 102, '2026-11-14', NULL),
(UUID(), 4, 102, '2026-11-21', NULL),
(UUID(), 4, 103, '2026-11-05', 'Cold'),
(UUID(), 4, 103, '2026-11-19', NULL),
(UUID(), 4, 104, '2026-11-12', 'Lunch outside'),
(UUID(), 4, 105, '2026-08-04', 'Last time the boots came out');

-- Leave the dormant table in step with the data.
CALL sp_stale_items(4);
