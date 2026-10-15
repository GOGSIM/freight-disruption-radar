\set ON_ERROR_STOP on
BEGIN;
SET LOCAL TIME ZONE 'UTC';
CREATE EXTENSION IF NOT EXISTS postgis;
\ir ../ddl/001_foundation.sql
\ir foundation_assertions.sql
\ir ../ddl/004_hazards.sql
\ir hazards_assertions.sql
ROLLBACK;
