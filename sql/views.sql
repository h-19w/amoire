USE amoire;
CREATE OR REPLACE VIEW v_item_wear_stats AS
SELECT ci.item_id,ci.public_id,ci.user_id,ci.name,ci.colour,ci.season,
       ci.style,ci.tags,ci.image_path,ci.price,ci.wear_count,
       cat.category_id,cat.name AS category_name,
       last_wear.last_worn,
       CASE WHEN ci.price IS NOT NULL AND ci.wear_count>0
            THEN ROUND(ci.price/ci.wear_count,2) ELSE NULL END AS cost_per_wear
FROM clothing_item ci
JOIN category cat ON cat.category_id=ci.category_id
LEFT JOIN (
 SELECT oi.item_id,wh.user_id,MAX(wh.worn_date) AS last_worn
 FROM outfit_item oi
 JOIN outfit o ON o.outfit_id=oi.outfit_id
 JOIN wear_history wh ON wh.outfit_id=o.outfit_id AND wh.user_id=o.user_id
 GROUP BY oi.item_id,wh.user_id
) last_wear ON last_wear.item_id=ci.item_id AND last_wear.user_id=ci.user_id;

CREATE OR REPLACE VIEW v_outfit_details AS
SELECT o.outfit_id,o.public_id AS outfit_public_id,o.user_id,
       o.name AS outfit_name,o.occasion,
       ci.item_id,ci.public_id AS item_public_id,ci.name AS item_name,
       ci.colour,cat.name AS category_name,
       (SELECT COUNT(*) FROM wear_history wh
        WHERE wh.outfit_id=o.outfit_id AND wh.user_id=o.user_id) AS times_worn
FROM outfit o
JOIN outfit_item oi ON oi.outfit_id=o.outfit_id
JOIN clothing_item ci ON ci.item_id=oi.item_id AND ci.user_id=o.user_id
JOIN category cat ON cat.category_id=ci.category_id;
