-- Vehicle years as a period (DCMS-V1.1-02): the last year of the production period; vehicle_year stays the first.
-- NULL: one year, or no year at all. 0: still in production. One ALTER, so it is applied completely or not at all.
ALTER TABLE diecast_models
  ADD COLUMN vehicle_year_end SMALLINT UNSIGNED NULL COMMENT '0: still in production',
  ADD CONSTRAINT ck_diecast_models_vehicle_year_end CHECK (vehicle_year_end IS NULL OR (vehicle_year IS NOT NULL AND (vehicle_year_end = 0 OR (vehicle_year < vehicle_year_end AND vehicle_year_end <= 9999))));
