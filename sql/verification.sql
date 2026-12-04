-- Execute AFTER schema.sql, routines.sql, seed.sql, views.sql.
USE amoire;
SELECT 'user' AS entity, COUNT(*) AS records FROM `user`
UNION ALL SELECT 'category', COUNT(*) FROM category
UNION ALL SELECT 'clothing_item', COUNT(*) FROM clothing_item
UNION ALL SELECT 'outfit', COUNT(*) FROM outfit
UNION ALL SELECT 'outfit_item', COUNT(*) FROM outfit_item
UNION ALL SELECT 'wear_history', COUNT(*) FROM wear_history;

SHOW FULL TABLES WHERE Table_type='VIEW';
SHOW TRIGGERS FROM amoire;
SHOW PROCEDURE STATUS WHERE Db='amoire';

-- Check integrity: should return no rows.
SELECT oi.outfit_id,oi.item_id FROM outfit_item oi
JOIN outfit o ON o.outfit_id=oi.outfit_id
JOIN clothing_item ci ON ci.item_id=oi.item_id
WHERE o.user_id<>ci.user_id;

-- Check wear count against all wear_history matching each item: should return NO rows.
SELECT ci.item_id,ci.wear_count,COUNT(wh.wear_id) AS expected_wear_count
FROM clothing_item ci
LEFT JOIN outfit_item oi ON oi.item_id=ci.item_id
LEFT JOIN wear_history wh ON wh.outfit_id=oi.outfit_id AND wh.user_id=ci.user_id
GROUP BY ci.item_id,ci.wear_count
HAVING ci.wear_count<>expected_wear_count;

SELECT * FROM v_item_wear_stats WHERE user_id=1 ORDER BY wear_count DESC,item_id;
SELECT * FROM v_outfit_details WHERE user_id=1 ORDER BY outfit_id,item_id;
CALL sp_stale_items(1);

-- Optional transactional trigger test: insert new wear, verify count, ROLLBACK all changes.
-- Run only AFTER initial tests and when session allows transactions.
START TRANSACTION;
SELECT wear_count AS before_insert FROM clothing_item WHERE item_id=1;
INSERT INTO wear_history (public_id,user_id,outfit_id,worn_date,notes)
VALUES (UUID(),1,1,'2020-01-01','TEST ONLY - rolled back');
SELECT wear_count AS after_insert FROM clothing_item WHERE item_id=1;
ROLLBACK;
SELECT wear_count AS after_rollback FROM clothing_item WHERE item_id=1;
