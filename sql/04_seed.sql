-- =====================================================================
-- Amoire — 04_seed.sql
-- Demo data. Run AFTER 03_routines.sql, because trg_wear_after_insert
-- maintains wear_count: the seed never writes wear_count directly.
--
-- Two users so the security tests (section 5.7) can run:
--   demo_a / DemoPass!2026   (user_id = 1)  12 items, 5 outfits
--   demo_b / DemoPass!2026   (user_id = 2)   3 items, 1 outfit
--
-- The distribution is deliberately uneven so the reports and the
-- dashboard have something to show:
--   items 1-4  worn often   (9-13 wears)
--   items 5-7  worn a few   (1-3 wears)
--   items 8,11,12           never worn      -> dormant (NULL last_worn)
--   item 10    last worn 2026-08-04         -> dormant (>90 days)
-- =====================================================================

USE amoire;

SET FOREIGN_KEY_CHECKS = 0;
TRUNCATE TABLE dormant_item;
TRUNCATE TABLE wear_history;
TRUNCATE TABLE outfit_item;
TRUNCATE TABLE outfit;
TRUNCATE TABLE clothing_item;
TRUNCATE TABLE category;
TRUNCATE TABLE app_user;
SET FOREIGN_KEY_CHECKS = 1;

-- ---------------------------------------------------------------------
-- Users (Argon2id hashes of 'DemoPass!2026')
-- ---------------------------------------------------------------------
INSERT INTO app_user (user_id, username, email, password_hash, role) VALUES
(1, 'demo_a', 'demo.a@amoire.test',
 '$argon2id$v=19$m=65536,t=3,p=4$vARZsbjwRrqeJgdssQyfcA$WxDRScRFeBCd3dHscQQSNQeHPyTnZlQzq0UtQraUuTU', 'user'),
(2, 'demo_b', 'demo.b@amoire.test',
 '$argon2id$v=19$m=65536,t=3,p=4$c5skW/etDh747xOG7Pj1ow$UBSUYHump2UPxqaBqcIg/MFGmyM/FAPHuUFAOmr1U5g', 'user'),
(3, 'admin',  'admin@amoire.test',
 '$argon2id$v=19$m=65536,t=3,p=4$vARZsbjwRrqeJgdssQyfcA$WxDRScRFeBCd3dHscQQSNQeHPyTnZlQzq0UtQraUuTU', 'admin');

-- ---------------------------------------------------------------------
-- Categories (global lookup, read-only for normal users)
-- ---------------------------------------------------------------------
INSERT INTO category (category_id, name, kind) VALUES
(1, 'Coats & Jackets', 'outerwear'),
(2, 'Shirts & Tops',   'top'),
(3, 'Trousers',        'bottom'),
(4, 'Shoes',           'shoes'),
(5, 'Sweaters',        'top'),
(6, 'Accessories',     'accessory');

-- ---------------------------------------------------------------------
-- demo_a clothing items
-- ---------------------------------------------------------------------
INSERT INTO clothing_item (item_id, user_id, category_id, name, colour, season, style, tags, image_path, price) VALUES
(1,  1, 1, 'Charcoal Wool Coat',   'Charcoal', 'Winter', 'Formal',     'wool, coat, winter',    'demo_images/item_01.jpg', 189.00),
(2,  1, 2, 'White Oxford Shirt',   'White',    'All',    'Smart casual','shirt, cotton, basic', 'demo_images/item_02.jpg',  45.00),
(3,  1, 3, 'Navy Chinos',          'Navy',     'All',    'Casual',     'trousers, chinos',      'demo_images/item_03.jpg',  59.00),
(4,  1, 4, 'Black Leather Sneakers','Black',   'All',    'Casual',     'shoes, leather',        'demo_images/item_04.jpg', 110.00),
(5,  1, 5, 'Olive Knit Sweater',   'Olive',    'Autumn', 'Casual',     'knit, sweater',         'demo_images/item_05.jpg',  78.00),
(6,  1, 2, 'Beige Linen Shirt',    'Beige',    'Summer', 'Casual',     'linen, shirt, summer',  'demo_images/item_06.jpg',  52.00),
(7,  1, 1, 'Blue Denim Jacket',    'Blue',     'Spring', 'Casual',     'denim, jacket',         'demo_images/item_07.jpg',  95.00),
(8,  1, 6, 'Grey Wool Scarf',      'Grey',     'Winter', 'Smart casual','scarf, wool, winter',  'demo_images/item_08.jpg',  32.00),
(9,  1, 6, 'Cream Canvas Tote',    'Cream',    'All',    'Casual',     'bag, tote, everyday',   'demo_images/item_09.jpg',  64.00),
(10, 1, 4, 'Brown Chelsea Boots',  'Brown',    'Autumn', 'Formal',     'boots, leather',        'demo_images/item_10.jpg', 145.00),
(11, 1, 6, 'Silk Pattern Scarf',   'Multi',    'All',    'Formal',     'scarf, silk',           'demo_images/item_11.jpg',  38.00),
(12, 1, 3, 'Cream Tailored Trousers','Cream',  'Summer', 'Formal',     'trousers, tailored',    'demo_images/item_12.jpg',  88.00);

-- ---------------------------------------------------------------------
-- demo_b clothing items (used only by the IDOR tests)
-- ---------------------------------------------------------------------
INSERT INTO clothing_item (item_id, user_id, category_id, name, colour, season, style, tags, image_path, price) VALUES
(13, 2, 2, 'Grey Hoodie',        'Grey',  'All',    'Casual', 'hoodie',  'demo_images/item_05.jpg', 55.00),
(14, 2, 3, 'Black Jeans',        'Black', 'All',    'Casual', 'jeans',   'demo_images/item_06.jpg', 70.00),
(15, 2, 4, 'White Running Shoes','White', 'All',    'Sport',  'shoes',   'demo_images/item_07.jpg', 95.00);

-- ---------------------------------------------------------------------
-- Outfits
-- ---------------------------------------------------------------------
INSERT INTO outfit (outfit_id, user_id, name, occasion) VALUES
(1, 1, 'Office Neutral',  'Work'),
(2, 1, 'Weekend Casual',  'Weekend'),
(3, 1, 'Cold Mornings',   'Work'),
(4, 1, 'Summer Lunch',    'Going out'),
(5, 1, 'Boots Day',       'Weekend'),
(6, 2, 'B Default Fit',   'Weekend');

-- ---------------------------------------------------------------------
-- Outfit pieces
-- ---------------------------------------------------------------------
INSERT INTO outfit_item (outfit_id, item_id) VALUES
(1, 1), (1, 2), (1, 3), (1, 4),
(2, 2), (2, 7), (2, 3), (2, 4),
(3, 1), (3, 5), (3, 3), (3, 4),
(4, 6), (4, 3), (4, 9),
(5, 1), (5, 5), (5, 3), (5, 10),
(6, 13), (6, 14), (6, 15);

-- ---------------------------------------------------------------------
-- Wear history.
-- The trigger increments wear_count for every item in the outfit,
-- so these rows produce the distribution described at the top.
-- ---------------------------------------------------------------------
INSERT INTO wear_history (user_id, outfit_id, worn_date, notes) VALUES
-- outfit 1 : 6 wears  -> items 1,2,3,4 each +6
(1, 1, '2026-11-02', 'Start of the week'),
(1, 1, '2026-11-09', NULL),
(1, 1, '2026-11-16', NULL),
(1, 1, '2026-11-23', 'Client meeting'),
(1, 1, '2026-11-26', NULL),
(1, 1, '2026-11-30', NULL),
-- outfit 2 : 3 wears  -> items 2,3,4,7 +3
(1, 2, '2026-11-07', 'Market'),
(1, 2, '2026-11-14', NULL),
(1, 2, '2026-11-21', NULL),
-- outfit 3 : 2 wears  -> items 1,3,4,5 +2
(1, 3, '2026-11-05', 'Cold'),
(1, 3, '2026-11-19', NULL),
-- outfit 4 : 1 wear   -> items 3,6,9 +1
(1, 4, '2026-11-12', 'Lunch outside'),
-- outfit 5 : 1 wear, 121 days ago -> item 10 dormant
(1, 5, '2026-08-04', 'Last time the boots came out'),
-- demo_b
(2, 6, '2026-11-25', NULL),
(2, 6, '2026-11-28', NULL);

-- ---------------------------------------------------------------------
-- Expected result after the trigger has done its work:
--   item 1 -> 9     item 5 -> 3    item  9 -> 1
--   item 2 -> 9     item 6 -> 1    item 10 -> 1
--   item 3 -> 13    item 7 -> 3    item 11 -> 0
--   item 4 -> 11    item 8 -> 0    item 12 -> 0
--
-- Verify with:
--   SELECT item_id, name, wear_count FROM clothing_item ORDER BY item_id;
--
-- Then populate the dormant table:
--   CALL sp_flag_dormant(1, 90);
--   CALL sp_flag_dormant(2, 90);
-- ---------------------------------------------------------------------
