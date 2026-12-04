CREATE DATABASE IF NOT EXISTS amoire CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE amoire;

CREATE TABLE IF NOT EXISTS `USER` (
  user_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(50) NOT NULL UNIQUE,
  email VARCHAR(254) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  failed_attempts TINYINT UNSIGNED NOT NULL DEFAULT 0,
  locked_until DATETIME NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS CATEGORY (
  category_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(50) NOT NULL UNIQUE,
  description VARCHAR(255) NULL
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS CLOTHING_ITEM (
  item_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  public_id CHAR(32) NOT NULL UNIQUE,
  user_id BIGINT UNSIGNED NOT NULL,
  category_id INT UNSIGNED NOT NULL,
  name VARCHAR(80) NOT NULL,
  colour VARCHAR(30) NOT NULL,
  price DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK(price >= 0),
  season ENUM('Spring','Summer','Autumn','Winter','All season') NOT NULL,
  style VARCHAR(30) NULL,
  tags VARCHAR(255) NULL,
  image_filename VARCHAR(255) NULL,
  wear_count INT UNSIGNED NOT NULL DEFAULT 0,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_item_user FOREIGN KEY(user_id) REFERENCES `USER`(user_id) ON DELETE CASCADE,
  CONSTRAINT fk_item_category FOREIGN KEY(category_id) REFERENCES CATEGORY(category_id),
  INDEX idx_item_owner(user_id), INDEX idx_item_category(category_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS OUTFIT (
  outfit_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  public_id CHAR(32) NOT NULL UNIQUE,
  user_id BIGINT UNSIGNED NOT NULL,
  name VARCHAR(80) NOT NULL,
  occasion VARCHAR(40) NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_outfit_user FOREIGN KEY(user_id) REFERENCES `USER`(user_id) ON DELETE CASCADE,
  INDEX idx_outfit_owner(user_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS OUTFIT_ITEM (
  outfit_id BIGINT UNSIGNED NOT NULL,
  item_id BIGINT UNSIGNED NOT NULL,
  PRIMARY KEY(outfit_id,item_id),
  CONSTRAINT fk_oi_outfit FOREIGN KEY(outfit_id) REFERENCES OUTFIT(outfit_id) ON DELETE CASCADE,
  CONSTRAINT fk_oi_item FOREIGN KEY(item_id) REFERENCES CLOTHING_ITEM(item_id) ON DELETE CASCADE
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS WEAR_HISTORY (
  history_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  public_id CHAR(32) NOT NULL UNIQUE,
  user_id BIGINT UNSIGNED NOT NULL,
  outfit_id BIGINT UNSIGNED NOT NULL,
  worn_date DATE NOT NULL,
  notes VARCHAR(255) NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_wear_user FOREIGN KEY(user_id) REFERENCES `USER`(user_id) ON DELETE CASCADE,
  CONSTRAINT fk_wear_outfit FOREIGN KEY(outfit_id) REFERENCES OUTFIT(outfit_id) ON DELETE CASCADE,
  INDEX idx_wear_owner_date(user_id,worn_date), INDEX idx_wear_outfit(outfit_id)
) ENGINE=InnoDB;

INSERT IGNORE INTO CATEGORY(name,description) VALUES
('Tops','Shirts, sweaters and blouses'),('Bottoms','Trousers, skirts and shorts'),
('Outerwear','Coats and jackets'),('Shoes','Shoes and boots'),('Accessories','Bags and accessories'),('Dresses','Dresses and jumpsuits');

DROP TRIGGER IF EXISTS trg_wear_before_insert;
DROP TRIGGER IF EXISTS trg_wear_after_insert;
DELIMITER $$
CREATE TRIGGER trg_wear_before_insert BEFORE INSERT ON WEAR_HISTORY FOR EACH ROW
BEGIN
  IF NEW.worn_date > CURRENT_DATE() THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Wear date cannot be in the future'; END IF;
  IF NOT EXISTS (SELECT 1 FROM OUTFIT WHERE outfit_id=NEW.outfit_id AND user_id=NEW.user_id) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Outfit must belong to the same user'; END IF;
END$$
CREATE TRIGGER trg_wear_after_insert AFTER INSERT ON WEAR_HISTORY FOR EACH ROW
BEGIN
  UPDATE CLOTHING_ITEM ci JOIN OUTFIT_ITEM oi ON oi.item_id=ci.item_id
  SET ci.wear_count=ci.wear_count+1 WHERE oi.outfit_id=NEW.outfit_id AND ci.user_id=NEW.user_id;
END$$
CREATE TRIGGER trg_wear_after_delete AFTER DELETE ON WEAR_HISTORY FOR EACH ROW
BEGIN
  UPDATE CLOTHING_ITEM ci JOIN OUTFIT_ITEM oi ON oi.item_id=ci.item_id
  SET ci.wear_count=GREATEST(ci.wear_count-1,0) WHERE oi.outfit_id=OLD.outfit_id AND ci.user_id=OLD.user_id;
END$$
DROP PROCEDURE IF EXISTS sp_flag_unworn_items$$
CREATE PROCEDURE sp_flag_unworn_items(IN p_user_id BIGINT UNSIGNED)
BEGIN
  DECLARE finished INT DEFAULT 0; DECLARE v_item BIGINT UNSIGNED;
  DECLARE item_cursor CURSOR FOR SELECT item_id FROM CLOTHING_ITEM WHERE user_id=p_user_id;
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET finished=1;
  DROP TEMPORARY TABLE IF EXISTS tmp_unworn_items;
  CREATE TEMPORARY TABLE tmp_unworn_items(item_id BIGINT UNSIGNED PRIMARY KEY);
  OPEN item_cursor;
  item_loop: LOOP FETCH item_cursor INTO v_item; IF finished=1 THEN LEAVE item_loop; END IF;
    IF NOT EXISTS(SELECT 1 FROM OUTFIT_ITEM oi JOIN WEAR_HISTORY wh ON wh.outfit_id=oi.outfit_id WHERE oi.item_id=v_item AND wh.user_id=p_user_id AND wh.worn_date>=DATE_SUB(CURRENT_DATE(),INTERVAL 90 DAY)) THEN
      INSERT IGNORE INTO tmp_unworn_items VALUES(v_item);
    END IF;
  END LOOP; CLOSE item_cursor;
  SELECT ci.public_id,ci.name,MAX(wh.worn_date) last_worn,DATEDIFF(CURRENT_DATE(),COALESCE(MAX(wh.worn_date),ci.created_at)) days_idle
  FROM tmp_unworn_items t JOIN CLOTHING_ITEM ci ON ci.item_id=t.item_id
  LEFT JOIN OUTFIT_ITEM oi ON oi.item_id=ci.item_id LEFT JOIN WEAR_HISTORY wh ON wh.outfit_id=oi.outfit_id AND wh.user_id=p_user_id
  GROUP BY ci.item_id ORDER BY last_worn;
END$$
DELIMITER ;

CREATE OR REPLACE VIEW v_item_wear_stats AS
SELECT ci.item_id,ci.public_id,ci.user_id,ci.name,ci.colour,ci.season,ci.price,ci.wear_count,
 c.name category_name,MAX(wh.worn_date) last_worn,
 CASE WHEN ci.wear_count>0 THEN ci.price/ci.wear_count ELSE NULL END cost_per_wear
FROM CLOTHING_ITEM ci JOIN CATEGORY c ON c.category_id=ci.category_id
LEFT JOIN OUTFIT_ITEM oi ON oi.item_id=ci.item_id LEFT JOIN WEAR_HISTORY wh ON wh.outfit_id=oi.outfit_id AND wh.user_id=ci.user_id
GROUP BY ci.item_id;
CREATE OR REPLACE VIEW v_outfit_details AS
SELECT o.outfit_id,o.public_id outfit_public_id,o.user_id,o.name outfit_name,o.occasion,
 ci.public_id item_public_id,ci.name item_name,c.name category_name,ci.colour
FROM OUTFIT o LEFT JOIN OUTFIT_ITEM oi ON oi.outfit_id=o.outfit_id
LEFT JOIN CLOTHING_ITEM ci ON ci.item_id=oi.item_id LEFT JOIN CATEGORY c ON c.category_id=ci.category_id;
