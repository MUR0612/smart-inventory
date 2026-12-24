-- Cover images (DECISIONS D23, D27): at most one re-encoded JPEG per item.
-- Adds an empty table only; items without a row have no cover.
CREATE TABLE model_covers (
  model_id    BIGINT UNSIGNED NOT NULL,
  content     MEDIUMBLOB NOT NULL,
  digest      BINARY(32) NOT NULL COMMENT 'SHA-256 of content',
  width       SMALLINT UNSIGNED NOT NULL,
  height      SMALLINT UNSIGNED NOT NULL,
  created_at  DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT 'when this content was stored',
  PRIMARY KEY (model_id),
  CONSTRAINT fk_model_covers_model FOREIGN KEY (model_id) REFERENCES diecast_models (id) ON DELETE CASCADE ON UPDATE RESTRICT,
  CONSTRAINT ck_model_covers_content CHECK (LENGTH(content) BETWEEN 1 AND 524288),
  CONSTRAINT ck_model_covers_width CHECK (width BETWEEN 1 AND 1280),
  CONSTRAINT ck_model_covers_height CHECK (height BETWEEN 1 AND 1280)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
