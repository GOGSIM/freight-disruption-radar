\set ON_ERROR_STOP on
-- Run after Alembic upgrade head (202610140001 or later), in a disposable DB.
BEGIN;
SET LOCAL TIME ZONE 'UTC';
\ir foundation_assertions.sql
\ir hazards_assertions.sql
ROLLBACK;
