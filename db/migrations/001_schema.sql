-- DCMS V1.0 schema: the seven business tables. Reviewed as CP-1.

CREATE TABLE countries (
  id    INT UNSIGNED NOT NULL AUTO_INCREMENT,
  code  CHAR(2) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  name  VARCHAR(100) NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_countries_code (code),
  CONSTRAINT ck_countries_code CHECK (REGEXP_LIKE(code, '^[A-Z]{2}$', 'c')),
  CONSTRAINT ck_countries_name CHECK (TRIM(name) <> '')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE car_brands (
  id                 INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name               VARCHAR(100) NOT NULL,
  normalized_name    VARCHAR(200) COLLATE utf8mb4_0900_bin NOT NULL,
  origin_country_id  INT UNSIGNED NULL,
  created_at         DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at         DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  UNIQUE KEY uq_car_brands_normalized_name (normalized_name),
  KEY ix_car_brands_origin_country_id (origin_country_id),
  CONSTRAINT fk_car_brands_origin_country FOREIGN KEY (origin_country_id) REFERENCES countries (id) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT ck_car_brands_name CHECK (TRIM(name) <> '' AND normalized_name <> '')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE model_manufacturers (
  id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name             VARCHAR(100) NOT NULL,
  normalized_name  VARCHAR(200) COLLATE utf8mb4_0900_bin NOT NULL,
  created_at       DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at       DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  UNIQUE KEY uq_model_manufacturers_normalized_name (normalized_name),
  CONSTRAINT ck_model_manufacturers_name CHECK (TRIM(name) <> '' AND normalized_name <> '')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE tags (
  id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name             VARCHAR(100) NOT NULL,
  normalized_name  VARCHAR(200) COLLATE utf8mb4_0900_bin NOT NULL,
  created_at       DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at       DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  UNIQUE KEY uq_tags_normalized_name (normalized_name),
  CONSTRAINT ck_tags_name CHECK (TRIM(name) <> '' AND normalized_name <> '')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE diecast_models (
  id                     BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  car_brand_id           INT UNSIGNED NOT NULL,
  model_manufacturer_id  INT UNSIGNED NOT NULL,
  model_name             VARCHAR(150) NOT NULL,
  generation             VARCHAR(50)  NULL,
  vehicle_variant        VARCHAR(150) NULL,
  vehicle_year           SMALLINT UNSIGNED NULL,
  market_country_id      INT UNSIGNED NULL,
  vehicle_category       VARCHAR(20) CHARACTER SET ascii COLLATE ascii_bin NULL,
  tuner                  VARCHAR(100) NULL,
  product_series         VARCHAR(100) NULL,
  product_code           VARCHAR(100) NULL,
  scale_denominator      SMALLINT UNSIGNED NULL,
  edition                VARCHAR(150) NULL,
  release_year           SMALLINT UNSIGNED NULL,
  color                  VARCHAR(100) NULL,
  livery                 VARCHAR(200) NULL,
  race_number            VARCHAR(20)  NULL,
  is_customized          BOOLEAN NOT NULL DEFAULT FALSE,
  customization_notes    TEXT NULL,
  identity_key           BINARY(32) NOT NULL,
  revision               BIGINT UNSIGNED NOT NULL DEFAULT 1,
  created_at             DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at             DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  UNIQUE KEY uq_diecast_models_identity_key (identity_key),
  KEY ix_diecast_models_car_brand_id (car_brand_id),
  KEY ix_diecast_models_manufacturer_id (model_manufacturer_id),
  KEY ix_diecast_models_market_country_id (market_country_id),
  KEY ix_diecast_models_vehicle_category (vehicle_category),
  KEY ix_diecast_models_scale_denominator (scale_denominator),
  KEY ix_diecast_models_product_code (product_code),
  KEY ix_diecast_models_created_at (created_at),
  CONSTRAINT fk_diecast_models_car_brand FOREIGN KEY (car_brand_id) REFERENCES car_brands (id) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT fk_diecast_models_manufacturer FOREIGN KEY (model_manufacturer_id) REFERENCES model_manufacturers (id) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT fk_diecast_models_market_country FOREIGN KEY (market_country_id) REFERENCES countries (id) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT ck_diecast_models_model_name CHECK (TRIM(model_name) <> ''),
  CONSTRAINT ck_diecast_models_vehicle_year CHECK (vehicle_year BETWEEN 1000 AND 9999),
  CONSTRAINT ck_diecast_models_release_year CHECK (release_year BETWEEN 1000 AND 9999),
  CONSTRAINT ck_diecast_models_scale CHECK (scale_denominator >= 1),
  CONSTRAINT ck_diecast_models_category CHECK (vehicle_category IN ('road', 'tuned', 'race', 'police', 'emergency', 'commercial', 'concept', 'other')),
  CONSTRAINT ck_diecast_models_is_customized CHECK (is_customized IN (0, 1)),
  CONSTRAINT ck_diecast_models_revision CHECK (revision >= 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE collections (
  model_id           BIGINT UNSIGNED NOT NULL,
  owned_quantity     INT UNSIGNED NOT NULL DEFAULT 0,
  preorder_quantity  INT UNSIGNED NOT NULL DEFAULT 0,
  is_wishlist        BOOLEAN NOT NULL DEFAULT FALSE,
  notes              TEXT NULL,
  created_at         DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at         DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (model_id),
  KEY ix_collections_owned_quantity (owned_quantity),
  KEY ix_collections_preorder_quantity (preorder_quantity),
  KEY ix_collections_is_wishlist (is_wishlist),
  CONSTRAINT fk_collections_model FOREIGN KEY (model_id) REFERENCES diecast_models (id) ON DELETE CASCADE ON UPDATE RESTRICT,
  CONSTRAINT ck_collections_is_wishlist CHECK (is_wishlist IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE diecast_model_tags (
  model_id  BIGINT UNSIGNED NOT NULL,
  tag_id    INT UNSIGNED NOT NULL,
  PRIMARY KEY (model_id, tag_id),
  KEY ix_diecast_model_tags_tag_model (tag_id, model_id),
  CONSTRAINT fk_diecast_model_tags_model FOREIGN KEY (model_id) REFERENCES diecast_models (id) ON DELETE CASCADE ON UPDATE RESTRICT,
  CONSTRAINT fk_diecast_model_tags_tag FOREIGN KEY (tag_id) REFERENCES tags (id) ON DELETE CASCADE ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
