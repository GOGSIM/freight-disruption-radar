\set ON_ERROR_STOP on
-- Run after agreed W2/W3/W4 Alembic migrations in a disposable database.
BEGIN;
\ir foundation_assertions.sql
\ir freight_assertions.sql
\ir roads_assertions.sql
ROLLBACK;
