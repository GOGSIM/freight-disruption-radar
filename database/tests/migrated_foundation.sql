\set ON_ERROR_STOP on
-- Запускать только на отдельной тестовой БД после миграций.
BEGIN;
\ir foundation_assertions.sql
ROLLBACK;
