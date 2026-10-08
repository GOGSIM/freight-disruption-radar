\set ON_ERROR_STOP on
-- Only after #3 implements the agreed W5 Alembic revision, in a disposable DB.
BEGIN;
SET LOCAL TIME ZONE 'UTC';
\ir foundation_assertions.sql
\ir hazards_assertions.sql
ROLLBACK;
