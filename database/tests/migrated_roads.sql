\set ON_ERROR_STOP on
-- Run in a separate empty database after alembic upgrade 202610200001 (W7)
-- or a later revision, before bootstrap, because freight_assertions uses commodity_mappings.
BEGIN;
\ir foundation_assertions.sql
\ir freight_assertions.sql
\set roads_reference_schema false
\ir roads_assertions.sql
ROLLBACK;
