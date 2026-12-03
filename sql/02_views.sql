-- =====================================================================
-- Amoire — 03_views.sql
-- Two views, each combining 2-3 tables.
-- Both expose user_id so every application query can add
--   WHERE user_id = <session user>
-- which is the IDOR defence required by section 5.3.
-- =====================================================================

USE amoire;

DROP VIEW IF EXISTS v_outfit_details;
DROP VIEW IF EXISTS v_item_wear_stats;

-- ---------------------------------------------------------------------
-- v_item_wear_stats
-- CLOTHING_ITEM + CATEGORY + last-worn date derived from WEAR_HISTORY
-- through OUTFIT_ITEM.  Adds cost per wear, the metric every commercial
-- wardrobe app hides behind a subscription.
-- ---------------------------------------------------------------------
CREATE VIEW v_item_wear_stats AS
SELECT
    ci.user_id,
    ci.item_id,
    ci.public_id,
    ci.name,
    ci.colour,
    ci.season,
    ci.style,
    ci.tags,
    ci.image_path,
    ci.price,
    ci.wear_count,
    c.category_id,
    c.name AS category_name,
    c.kind AS category_kind,
    (SELECT MAX(wh.worn_date)
       FROM wear_history wh
       JOIN outfit_item  oi ON oi.outfit_id = wh.outfit_id
      WHERE oi.item_id = ci.item_id)                          AS last_worn,
    CASE
      WHEN ci.wear_count = 0 THEN NULL
      ELSE ROUND(ci.price / ci.wear_count, 2)
    END                                                       AS cost_per_wear,
    CASE
      WHEN ci.wear_count = 0 THEN 0
      ELSE 1
    END                                                       AS ever_worn
FROM clothing_item ci
JOIN category c ON c.category_id = ci.category_id;

-- ---------------------------------------------------------------------
-- v_outfit_details
-- OUTFIT + OUTFIT_ITEM + CLOTHING_ITEM + CATEGORY, one row per piece.
-- Used by report 2 and by the outfit builder's read-back.
-- ---------------------------------------------------------------------
CREATE VIEW v_outfit_details AS
SELECT
    o.user_id,
    o.outfit_id,
    o.public_id          AS outfit_public_id,
    o.name              AS outfit_name,
    o.occasion,
    o.created_at        AS outfit_created_at,
    ci.item_id,
    ci.public_id        AS item_public_id,
    ci.name             AS item_name,
    ci.colour,
    ci.season,
    ci.style,
    ci.image_path,
    ci.price,
    ci.wear_count,
    c.name              AS category_name,
    c.kind              AS category_kind
FROM outfit o
JOIN outfit_item   oi ON oi.outfit_id = o.outfit_id
JOIN clothing_item ci ON ci.item_id   = oi.item_id
JOIN category       c ON c.category_id = ci.category_id;
