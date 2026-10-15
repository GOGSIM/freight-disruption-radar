# Week 5 — участник №1

Ветка: `week-5`, основана на локальном `week-4` (937df72), включая W3 main.
Обновлено: 2026-10-14. Основание — README Week 5 и раздел 2.7 об ownership БД.
PR: https://github.com/GOGSIM/freight-disruption-radar/pull/17, base `main`.
Исправления ревью включают новую миграцию 202610140001, provider vocabulary, MultiPoint и W5 SQL в CI.

## Подготовлено

- [x] Reference hazard_types / hazard_events / hazard_geometries.
- [x] Confidence, методы/параметры геометрии, event и geometry provenance.
- [x] GiST, FK/UNIQUE/CHECK, UTC/диапазоны/валидность геометрии.
- [x] Reference bbox/time/type/release export с явным лимитом и truncated.
- [x] Reference и migrated SQL runners; migrated применяется после миграции 202610140001.
- [x] HazardLayer и event detail card в существующей MapLibre-странице.
- [x] Freight zones + roads + route + hazards на synthetic preview.
- [x] Source/method/confidence, empty/error/retry, защита от устаревших ответов.
- [x] Описание модели и интеграции с №3.

## Проверено локально

- PostgreSQL 18/PostGIS: reference_hazards.sql, 23 негативных сценария W2 и
  30 W5, позитивные случаи и фильтры; завершение ROLLBACK.
- Frontend Node 24: 24 теста (9 W5 + 15 прежних), typecheck, lint и build.
- Браузер: preview загружается, доступен выбор события и карточка
  synthetic / fixture / 100% confidence; дороги, зоны, hazard отображаются.
  Переключатель hazards очищает выбор; Reload data восстанавливает данные.
  Проверены узкая и desktop-компоновка; browser console без ошибок.

## Остаётся для командной приёмки

- [x] Подготовлена Alembic-миграция 202610140001.
- [ ] Review №1/№3 и подтверждение нового CI.
- [ ] Синхронизация SQLAlchemy metadata с миграциями W4/W5 (общий технический долг).
- [ ] NOAA/FEMA ingestion, GDACS skeleton и bbox/time/type API участника №3.
- [ ] Risk abstraction / route metrics / comparison участника №2.
- [ ] Live freight spatial endpoint и multi-geometry detail контракт с №3.
- [ ] Полный W5 DoD на реальных данных после интеграции.

Synthetic preview закрывает локальную визуальную проверку части №1,
но не подтверждает завершение Week 5 всей командой.

## Проверка исправлений ревью, 2026-10-14

- 40 frontend-тестов, включая FEMA MultiPoint: PASS.
- Reference и migrated SQL: PASS в отдельном PostgreSQL 18/PostGIS.
- Alembic upgrade head → downgrade -1 → upgrade head и повтор migrated SQL: PASS.
- Проверено исчезновение hazard_events после downgrade.
- В CI добавлены отдельные БД для reference и migrated W5 и повтор SQL после migration cycle.
- Производственные NOAA/FEMA/GDACS ingest и API round-trip этим прогоном не подтверждены.
- Новая миграция не применяется автоматически к локальной учебной freight_w6,
  где таблицы ранее создавались вручную; она проверена на чистой тестовой БД.
