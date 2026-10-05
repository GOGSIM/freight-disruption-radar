# Week 3 — участник №1

Рабочая ветка: `week-3`. Подготовлены SQL-дизайн, экран аналитики и результаты тестов для review.
Основа включает опубликованные исправления W2 до 57174f6.

## Подготовлено

- [x] Reference SQL: freight_zones, freight_flows, commodity_mappings.
- [x] Ограничения, стратегия индексов, стабильные ключи для повторного ingest.
- [x] Параметризованный запрос freight summary с фильтрами и раздельными валютами/базами цен.
- [x] Правила единиц измерения и вопросы для review FAF loader.
- [x] Экран аналитики: layout, фильтры, loading/error/empty и reset/retry.
- [x] Полные строки dev-mini как versioned UI fixture; текущий live API не подменён.
- [x] Подготовлены SQL assertions и транзакционные runner для reference/migrated DB.

## Проверено 2026-09-30

- [x] Восемь frontend-тестов прошли, включая четыре новых для аналитики.
- [x] Frontend build и синтаксические проверки JavaScript прошли.
- [x] В браузере: исходная сводка, фильтр Food, reset, повреждённый ответ,
  пустой ответ и восстановление после retry. Данные в dist после проверки восстановлены.
- [x] W2 reference SQL: позитивные проверки и 23 уникальных негативных сценария
  прошли в отдельном PostgreSQL 18; транзакция откатилась.
- [x] W3 reference SQL выполнен в отдельном PostgreSQL 18.6 / PostGIS 3.6.3:
  позитивные проверки, 20 уникальных негативных сценариев и проверки сводки прошли.
- [x] После ROLLBACK схемы meta/core и тестовое расширение отсутствуют.
- [x] Повторно прошли 8 frontend-тестов, typecheck, lint и build.
  Подробности: [отчёт проверки](week-3-test-results.md).

## Следующая интеграция с №3

- [ ] Review SQL и перенос в Alembic; upgrade/downgrade/upgrade.
- [x] Подготовить отдельную тестовую среду PostGIS и выполнить reference runner.
- [ ] После появления Alembic W3 выполнить migrated_freight.sql и migration cycle.
- [ ] Подтвердить short tons/базу цен по metadata выбранного FAF release.
- [ ] Проверить реальные FAF rows, quarantine и idempotency загрузки.
- [ ] Согласовать фильтры в Pydantic/OpenAPI и подключить frontend к real summary.
- [ ] Измерить запросы на реальных данных и скорректировать индексы.

Командный W3 DoD (реальные данные в БД и на frontend) пока не закрыт.
Текущий frontend остаётся в существующем JS build; переход на React/Vite — отдельная
согласованная основа проекта, здесь не подменяем сборку участника №2.
