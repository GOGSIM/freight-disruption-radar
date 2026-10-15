-- Run on an existing app demo-state database, without reloading its demo data.
BEGIN;
ALTER TABLE app.hazards ALTER COLUMN severity DROP NOT NULL;
COMMIT;
