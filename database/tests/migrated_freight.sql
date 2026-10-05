\set ON_ERROR_STOP on
-- Requires W2 + agreed W3 migration in a disposable test database.
BEGIN;
\ir foundation_assertions.sql
\ir freight_assertions.sql
ROLLBACK;
