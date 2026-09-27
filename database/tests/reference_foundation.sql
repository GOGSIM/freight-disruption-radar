\set ON_ERROR_STOP on
BEGIN;
\ir ../ddl/001_foundation.sql
\ir foundation_assertions.sql
ROLLBACK;
