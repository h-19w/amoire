-- =====================================================================
-- Amoire — 04_routines.sql
--   trg_wear_after_insert   : AFTER INSERT on WEAR_HISTORY -> wear_count +1
--   trg_wear_no_future      : BEFORE INSERT on WEAR_HISTORY -> reject future dates
--   trg_outfit_item_owner   : BEFORE INSERT on OUTFIT_ITEM  -> same-owner guarantee
--   sp_flag_dormant         : cursor, flags items not worn for N days
--
-- Every routine drops first so the file is re-runnable.
-- =====================================================================

USE amoire;

DROP PROCEDURE IF EXISTS sp_flag_dormant;
DROP TRIGGER IF EXISTS trg_wear_after_insert;
DROP TRIGGER IF EXISTS trg_wear_no_future;
DROP TRIGGER IF EXISTS trg_outfit_item_owner;

DELIMITER $$

-- ---------------------------------------------------------------------
-- 1. wear_count maintenance
--    Fires once per WEAR_HISTORY row and bumps every item in that outfit.
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_wear_after_insert
AFTER INSERT ON wear_history
FOR EACH ROW
BEGIN
    UPDATE clothing_item ci
    JOIN outfit_item oi ON oi.item_id = ci.item_id
    SET ci.wear_count = ci.wear_count + 1
    WHERE oi.outfit_id = NEW.outfit_id;
END$$

-- ---------------------------------------------------------------------
-- 2. future dates
--    MySQL CHECK constraints cannot reference CURRENT_DATE, so the rule
--    is enforced here as well as in the application (section 3 note).
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_wear_no_future
BEFORE INSERT ON wear_history
FOR EACH ROW
BEGIN
    IF NEW.worn_date > CURDATE() THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'worn_date cannot be in the future';
    END IF;
END$$

-- ---------------------------------------------------------------------
-- 3. same-owner guarantee on the many-to-many link
--    Prevents a bug in the application from linking one user's item to
--    another user's outfit.
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_outfit_item_owner
BEFORE INSERT ON outfit_item
FOR EACH ROW
BEGIN
    DECLARE v_outfit_owner INT UNSIGNED;
    DECLARE v_item_owner   INT UNSIGNED;

    SELECT user_id INTO v_outfit_owner FROM outfit        WHERE outfit_id = NEW.outfit_id;
    SELECT user_id INTO v_item_owner   FROM clothing_item WHERE item_id   = NEW.item_id;

    IF v_outfit_owner <> v_item_owner THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'outfit and item belong to different users';
    END IF;
END$$

-- ---------------------------------------------------------------------
-- 4. cursor procedure
--    Loops over one user's clothing items, flags any item whose most
--    recent wear is NULL or older than p_days, and writes the result to
--    dormant_item so the web app can read it on another connection.
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_flag_dormant(IN p_user_id INT UNSIGNED, IN p_days INT)
BEGIN
    DECLARE v_done   INT DEFAULT 0;
    DECLARE v_item   INT UNSIGNED;
    DECLARE v_last   DATE;
    DECLARE v_idle   INT;

    DECLARE cur_items CURSOR FOR
        SELECT ci.item_id,
               (SELECT MAX(wh.worn_date)
                  FROM wear_history wh
                  JOIN outfit_item  oi ON oi.outfit_id = wh.outfit_id
                 WHERE oi.item_id = ci.item_id)
          FROM clothing_item ci
         WHERE ci.user_id = p_user_id;

    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done = 1;

    DELETE FROM dormant_item WHERE user_id = p_user_id;

    OPEN cur_items;

    read_loop: LOOP
        FETCH cur_items INTO v_item, v_last;
        IF v_done = 1 THEN
            LEAVE read_loop;
        END IF;

        IF v_last IS NULL OR v_last < DATE_SUB(CURDATE(), INTERVAL p_days DAY) THEN
            SET v_idle = IF(v_last IS NULL, 9999, DATEDIFF(CURDATE(), v_last));
            INSERT INTO dormant_item (user_id, item_id, last_worn, days_idle)
            VALUES (p_user_id, v_item, v_last, v_idle);
        END IF;
    END LOOP;

    CLOSE cur_items;
END$$

DELIMITER ;

-- ---------------------------------------------------------------------
-- Run it once so the demo dashboard has data to show:
--   CALL sp_flag_dormant(1, 90);
-- ---------------------------------------------------------------------
