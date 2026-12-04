USE amoire;
DELIMITER $$

-- Reject cross-owner outfit pieces even if a route forgets its ownership check.
CREATE TRIGGER trg_outfit_item_owner_before_insert
BEFORE INSERT ON outfit_item FOR EACH ROW
BEGIN
 DECLARE outfit_owner BIGINT UNSIGNED;
 DECLARE item_owner BIGINT UNSIGNED;
 IF EXISTS (SELECT 1 FROM wear_history WHERE outfit_id=NEW.outfit_id) THEN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Cannot change an outfit after wear events';
 END IF;
 SELECT user_id INTO outfit_owner FROM outfit WHERE outfit_id=NEW.outfit_id;
 SELECT user_id INTO item_owner FROM clothing_item WHERE item_id=NEW.item_id;
 IF outfit_owner IS NULL OR item_owner IS NULL OR outfit_owner <> item_owner THEN
   SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Outfit and item must belong to the same user';
 END IF;
END$$

CREATE TRIGGER trg_outfit_item_before_delete
BEFORE DELETE ON outfit_item FOR EACH ROW
BEGIN
 IF EXISTS (SELECT 1 FROM wear_history WHERE outfit_id=OLD.outfit_id) THEN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Delete wear history before changing worn outfit';
 END IF;
END$$

CREATE TRIGGER trg_outfit_item_before_update
BEFORE UPDATE ON outfit_item FOR EACH ROW
BEGIN
 SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Change outfit items using delete plus insert';
END$$

CREATE TRIGGER trg_wear_before_insert
BEFORE INSERT ON wear_history FOR EACH ROW
BEGIN
 IF NEW.worn_date > CURRENT_DATE() THEN
   SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Worn date cannot be in the future';
 END IF;
 IF NOT EXISTS (SELECT 1 FROM outfit WHERE outfit_id=NEW.outfit_id AND user_id=NEW.user_id) THEN
   SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Wear record belongs to wrong user';
 END IF;
END$$

-- Important: inserts increase wear_count; seed.sql runs AFTER routines.sql.
CREATE TRIGGER trg_wear_after_insert
AFTER INSERT ON wear_history FOR EACH ROW
BEGIN
 UPDATE clothing_item ci
 JOIN outfit_item oi ON oi.item_id=ci.item_id
 SET ci.wear_count=ci.wear_count+1
 WHERE oi.outfit_id=NEW.outfit_id AND ci.user_id=NEW.user_id;
END$$

-- Maintain consistency if the app deletes a wear event.
CREATE TRIGGER trg_wear_after_delete
AFTER DELETE ON wear_history FOR EACH ROW
BEGIN
 UPDATE clothing_item ci
 JOIN outfit_item oi ON oi.item_id=ci.item_id
 SET ci.wear_count=GREATEST(ci.wear_count-1,0)
 WHERE oi.outfit_id=OLD.outfit_id AND ci.user_id=OLD.user_id;
END$$

-- Prevent editing owner/outfit of an existing wear record: delete and reinsert instead.
CREATE TRIGGER trg_wear_before_update
BEFORE UPDATE ON wear_history FOR EACH ROW
BEGIN
 IF NEW.user_id<>OLD.user_id OR NEW.outfit_id<>OLD.outfit_id THEN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Reassign a wear record by delete + insert';
 END IF;
 IF NEW.worn_date>CURRENT_DATE() THEN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Worn date cannot be in the future';
 END IF;
END$$

-- Procedure with an actual MySQL cursor: returns items not worn within 90 days.
-- It writes only to a session-local temporary table, never modifies production data.
CREATE PROCEDURE sp_stale_items(IN p_user_id BIGINT UNSIGNED)
BEGIN
 DECLARE v_done BOOLEAN DEFAULT FALSE;
 DECLARE v_item_id BIGINT UNSIGNED;
 DECLARE v_item_name VARCHAR(160);
 DECLARE v_last DATE;
 DECLARE cur CURSOR FOR
   SELECT ci.item_id, ci.name, MAX(wh.worn_date)
   FROM clothing_item ci
   LEFT JOIN outfit_item oi ON oi.item_id=ci.item_id
   LEFT JOIN wear_history wh ON wh.outfit_id=oi.outfit_id AND wh.user_id=ci.user_id
   WHERE ci.user_id=p_user_id
   GROUP BY ci.item_id,ci.name;
 DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done=TRUE;

 DROP TEMPORARY TABLE IF EXISTS temp_stale_items;
 CREATE TEMPORARY TABLE temp_stale_items (
  item_id BIGINT UNSIGNED PRIMARY KEY,
  name VARCHAR(160) NOT NULL,
  last_worn DATE NULL,
  days_since_worn INT NULL
 );
 OPEN cur;
 read_loop: LOOP
   FETCH cur INTO v_item_id,v_item_name,v_last;
   IF v_done THEN LEAVE read_loop; END IF;
   IF v_last IS NULL OR v_last < DATE_SUB(CURRENT_DATE(),INTERVAL 90 DAY) THEN
     INSERT INTO temp_stale_items VALUES (
       v_item_id,v_item_name,v_last,
       IF(v_last IS NULL,NULL,DATEDIFF(CURRENT_DATE(),v_last))
     );
   END IF;
 END LOOP;
 CLOSE cur;
 SELECT * FROM temp_stale_items ORDER BY (last_worn IS NOT NULL),last_worn,item_id;
END$$
DELIMITER ;
