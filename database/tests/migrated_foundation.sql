\set ON_ERROR_STOP on
-- Only a disposable migrated database; no production data.
BEGIN;
\ir foundation_assertions.sql
ROLLBACK;
