-- Amoire / CPS3740 — Member A
-- Compatible with MySQL 8.0.31+. Run on a NEW local development database.
-- All names are snake_case; MySQL table `user` is quoted for portability.
CREATE DATABASE IF NOT EXISTS amoire CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE amoire;

CREATE TABLE `user` (
  user_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  public_id CHAR(36) NOT NULL UNIQUE,
  username VARCHAR(50) NOT NULL UNIQUE,
  email VARCHAR(254) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(10) NOT NULL DEFAULT 'user',
  failed_login_count INT UNSIGNED NOT NULL DEFAULT 0,
  locked_until DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT chk_user_role CHECK (role IN ('user','admin')),
  CONSTRAINT chk_user_failures CHECK (failed_login_count >= 0)
) ENGINE=InnoDB;

CREATE TABLE category (
  category_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(80) NOT NULL UNIQUE,
  kind VARCHAR(40) NOT NULL,
  CONSTRAINT chk_category_kind CHECK (LENGTH(TRIM(kind)) > 0)
) ENGINE=InnoDB;

CREATE TABLE clothing_item (
  item_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  public_id CHAR(36) NOT NULL UNIQUE,
  user_id BIGINT UNSIGNED NOT NULL,
  category_id INT UNSIGNED NOT NULL,
  name VARCHAR(160) NOT NULL,
  colour VARCHAR(60),
  season VARCHAR(10) NOT NULL DEFAULT 'All',
  style VARCHAR(60),
  tags VARCHAR(255),
  image_path VARCHAR(255) UNIQUE,
  price DECIMAL(10,2) NULL,
  wear_count INT UNSIGNED NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  -- Provenance for sourced public product records (not private wardrobe ownership).
  source_product_id BIGINT UNSIGNED NULL,
  source_dataset_url VARCHAR(500) NULL,
  CONSTRAINT fk_clothing_user FOREIGN KEY (user_id) REFERENCES `user`(user_id) ON DELETE CASCADE,
  CONSTRAINT fk_clothing_category FOREIGN KEY (category_id) REFERENCES category(category_id),
  CONSTRAINT chk_clothing_name CHECK (LENGTH(TRIM(name)) > 0),
  CONSTRAINT chk_clothing_season CHECK (season IN ('Spring','Summer','Autumn','Winter','All')),
  CONSTRAINT chk_clothing_price CHECK (price IS NULL OR price >= 0),
  CONSTRAINT chk_clothing_wears CHECK (wear_count >= 0),
  INDEX idx_clothing_user_category (user_id,category_id),
  INDEX idx_clothing_user_name (user_id,name)
) ENGINE=InnoDB;

CREATE TABLE outfit (
  outfit_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  public_id CHAR(36) NOT NULL UNIQUE,
  user_id BIGINT UNSIGNED NOT NULL,
  name VARCHAR(100) NOT NULL,
  occasion VARCHAR(100),
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_outfit_user_name (user_id,name),
  UNIQUE KEY uq_outfit_owner_pair (outfit_id,user_id),
  CONSTRAINT fk_outfit_user FOREIGN KEY (user_id) REFERENCES `user`(user_id) ON DELETE CASCADE,
  CONSTRAINT chk_outfit_name CHECK (LENGTH(TRIM(name)) > 0)
) ENGINE=InnoDB;

CREATE TABLE outfit_item (
  outfit_id BIGINT UNSIGNED NOT NULL,
  item_id BIGINT UNSIGNED NOT NULL,
  PRIMARY KEY (outfit_id,item_id),
  CONSTRAINT fk_oi_outfit FOREIGN KEY (outfit_id) REFERENCES outfit(outfit_id) ON DELETE CASCADE,
  CONSTRAINT fk_oi_item FOREIGN KEY (item_id) REFERENCES clothing_item(item_id) ON DELETE CASCADE,
  INDEX idx_oi_item (item_id)
) ENGINE=InnoDB;

CREATE TABLE wear_history (
  wear_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  public_id CHAR(36) NOT NULL UNIQUE,
  user_id BIGINT UNSIGNED NOT NULL,
  outfit_id BIGINT UNSIGNED NOT NULL,
  worn_date DATE NOT NULL,
  notes VARCHAR(500),
  CONSTRAINT fk_wear_user FOREIGN KEY (user_id) REFERENCES `user`(user_id) ON DELETE CASCADE,
  CONSTRAINT fk_wear_outfit_owner FOREIGN KEY (outfit_id,user_id)
    REFERENCES outfit(outfit_id,user_id) ON DELETE RESTRICT,
  UNIQUE KEY uq_wear_user_outfit_date (user_id,outfit_id,worn_date),
  INDEX idx_wear_user_date (user_id,worn_date)
) ENGINE=InnoDB;
