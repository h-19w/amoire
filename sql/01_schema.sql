-- =====================================================================
-- Amoire — Digital Wardrobe & Outfit Planner
-- 01_schema.sql : database, 7 tables, constraints, indexes
--
-- Run order: 01_schema.sql -> 02_views.sql -> 03_routines.sql -> 04_seed.sql
-- (routines must exist before seed, because the trigger maintains wear_count)
--
-- Naming note: the specification calls the user table "USER". We use
-- APP_USER because USER is a MySQL built-in function name and because
-- table-name case sensitivity differs between Windows, macOS and Linux
-- (lower_case_table_names). All identifiers are lower snake_case so the
-- scripts behave identically on every member's machine.
-- =====================================================================

CREATE DATABASE IF NOT EXISTS amoire
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

USE amoire;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS dormant_item;
DROP TABLE IF EXISTS wear_history;
DROP TABLE IF EXISTS outfit_item;
DROP TABLE IF EXISTS outfit;
DROP TABLE IF EXISTS clothing_item;
DROP TABLE IF EXISTS category;
DROP TABLE IF EXISTS app_user;
SET FOREIGN_KEY_CHECKS = 1;

-- ---------------------------------------------------------------------
-- APP_USER
-- ---------------------------------------------------------------------
CREATE TABLE app_user (
  user_id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  public_id          CHAR(36)     NOT NULL DEFAULT (UUID()),
  username           VARCHAR(50)  NOT NULL,
  email              VARCHAR(120) NOT NULL,
  password_hash      VARCHAR(255) NOT NULL,
  role               VARCHAR(10)  NOT NULL DEFAULT 'user',
  failed_login_count INT UNSIGNED NOT NULL DEFAULT 0,
  locked_until       DATETIME     NULL,
  created_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

  CONSTRAINT uq_user_username UNIQUE (username),
  CONSTRAINT uq_user_email    UNIQUE (email),
  CONSTRAINT uq_user_public   UNIQUE (public_id),
  CONSTRAINT ck_user_role     CHECK (role IN ('user', 'admin')),
  CONSTRAINT ck_user_email    CHECK (email LIKE '%_@_%._%')
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- CATEGORY  (global lookup table, seeded by admin, read-only for users)
-- ---------------------------------------------------------------------
CREATE TABLE category (
  category_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  name        VARCHAR(40) NOT NULL,
  kind        VARCHAR(20) NOT NULL,

  CONSTRAINT uq_category_name UNIQUE (name),
  CONSTRAINT ck_category_kind CHECK (kind IN ('top', 'bottom', 'dress',
                                              'outerwear', 'shoes', 'accessory'))
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- CLOTHING_ITEM
-- ---------------------------------------------------------------------
CREATE TABLE clothing_item (
  item_id     INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  public_id   CHAR(36)     NOT NULL DEFAULT (UUID()),
  user_id     INT UNSIGNED NOT NULL,
  category_id INT UNSIGNED NOT NULL,
  name        VARCHAR(80)  NOT NULL,
  colour      VARCHAR(30)  NOT NULL,
  season      VARCHAR(10)  NOT NULL,
  style       VARCHAR(30)  NULL,
  tags        VARCHAR(255) NULL,
  image_path  VARCHAR(255) NOT NULL,
  price       DECIMAL(10,2) NOT NULL DEFAULT 0.00,
  wear_count  INT UNSIGNED NOT NULL DEFAULT 0,
  created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

  CONSTRAINT uq_item_public UNIQUE (public_id),
  CONSTRAINT fk_item_user     FOREIGN KEY (user_id)     REFERENCES app_user (user_id)     ON DELETE CASCADE,
  CONSTRAINT fk_item_category FOREIGN KEY (category_id) REFERENCES category (category_id) ON DELETE RESTRICT,
  CONSTRAINT ck_item_season CHECK (season IN ('Spring', 'Summer', 'Autumn', 'Winter', 'All')),
  CONSTRAINT ck_item_price  CHECK (price >= 0),
  CONSTRAINT ck_item_wear   CHECK (wear_count >= 0)
) ENGINE = InnoDB;

CREATE INDEX ix_item_user     ON clothing_item (user_id);
CREATE INDEX ix_item_category ON clothing_item (category_id);
CREATE INDEX ix_item_season   ON clothing_item (season);

-- ---------------------------------------------------------------------
-- OUTFIT
-- ---------------------------------------------------------------------
CREATE TABLE outfit (
  outfit_id  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  public_id  CHAR(36)     NOT NULL DEFAULT (UUID()),
  user_id    INT UNSIGNED NOT NULL,
  name       VARCHAR(80)  NOT NULL,
  occasion   VARCHAR(40)  NULL,
  created_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

  CONSTRAINT uq_outfit_public UNIQUE (public_id),
  CONSTRAINT uq_outfit_name   UNIQUE (user_id, name),
  CONSTRAINT fk_outfit_user   FOREIGN KEY (user_id) REFERENCES app_user (user_id) ON DELETE CASCADE
) ENGINE = InnoDB;

CREATE INDEX ix_outfit_user ON outfit (user_id);

-- ---------------------------------------------------------------------
-- OUTFIT_ITEM  (resolves the many-to-many link)
-- ---------------------------------------------------------------------
CREATE TABLE outfit_item (
  outfit_id INT UNSIGNED NOT NULL,
  item_id   INT UNSIGNED NOT NULL,

  PRIMARY KEY (outfit_id, item_id),
  CONSTRAINT fk_oi_outfit FOREIGN KEY (outfit_id) REFERENCES outfit (outfit_id)        ON DELETE CASCADE,
  CONSTRAINT fk_oi_item   FOREIGN KEY (item_id)   REFERENCES clothing_item (item_id)   ON DELETE CASCADE
) ENGINE = InnoDB;

CREATE INDEX ix_oi_item ON outfit_item (item_id);

-- ---------------------------------------------------------------------
-- WEAR_HISTORY
-- ---------------------------------------------------------------------
CREATE TABLE wear_history (
  wear_id    INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  public_id  CHAR(36)  NOT NULL DEFAULT (UUID()),
  user_id    INT UNSIGNED NOT NULL,
  outfit_id  INT UNSIGNED NOT NULL,
  worn_date  DATE      NOT NULL,
  notes      VARCHAR(255) NULL,

  CONSTRAINT uq_wear_public UNIQUE (public_id),
  CONSTRAINT uq_wear_once   UNIQUE (user_id, outfit_id, worn_date),
  CONSTRAINT fk_wear_user   FOREIGN KEY (user_id)   REFERENCES app_user (user_id)  ON DELETE CASCADE,
  CONSTRAINT fk_wear_outfit FOREIGN KEY (outfit_id) REFERENCES outfit (outfit_id)  ON DELETE CASCADE
) ENGINE = InnoDB;

CREATE INDEX ix_wear_user   ON wear_history (user_id);
CREATE INDEX ix_wear_date   ON wear_history (worn_date);

-- ---------------------------------------------------------------------
-- DORMANT_ITEM  (output table written by the cursor procedure)
-- The application reads this table to render the "forgotten pieces" card.
-- A real table rather than a TEMPORARY one because the procedure and the
-- web request run on different connections.
-- ---------------------------------------------------------------------
CREATE TABLE dormant_item (
  user_id    INT UNSIGNED NOT NULL,
  item_id    INT UNSIGNED NOT NULL,
  last_worn  DATE     NULL,
  days_idle  INT      NOT NULL DEFAULT 0,

  PRIMARY KEY (user_id, item_id),
  CONSTRAINT fk_dormant_user FOREIGN KEY (user_id) REFERENCES app_user (user_id)      ON DELETE CASCADE,
  CONSTRAINT fk_dormant_item FOREIGN KEY (item_id) REFERENCES clothing_item (item_id) ON DELETE CASCADE,
  CONSTRAINT ck_dormant_days CHECK (days_idle >= 0)
) ENGINE = InnoDB;

-- =====================================================================
-- 7 tables: APP_USER, CATEGORY, CLOTHING_ITEM, OUTFIT, OUTFIT_ITEM,
--           WEAR_HISTORY, DORMANT_ITEM
-- =====================================================================
