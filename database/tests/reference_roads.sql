\set ON_ERROR_STOP on
BEGIN;
CREATE EXTENSION IF NOT EXISTS postgis;
\ir ../ddl/001_foundation.sql
\ir foundation_assertions.sql
\ir ../ddl/002_freight.sql
\ir freight_assertions.sql
\ir ../ddl/003_roads.sql
\set roads_reference_schema true
\ir roads_assertions.sql
ROLLBACK;
