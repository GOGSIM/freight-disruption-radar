# Week 5 — участник №1

Ветка: `week-5`, основана на локальном `week-4` (937df72), включая W3 main.
Дата: 2026-10-05. Основание — README Week 5 и раздел 2.7 об ownership БД.
Изменения подготовлены для commit/push ветки `week-5`; Issue/PR не создавались.
Перед командным PR нужно согласовать зависимость от W4 и актуальную базовую ветку.

## Подготовлено

- [x] Reference hazard_types / hazard_events / hazard_geometries.
- [x] Confidence, методы/параметры геометрии, event и geometry provenance.
- [x] GiST, FK/UNIQUE/CHECK, UTC/диапазоны/валидность геометрии.
- [x] Reference bbox/time/type/release export с явным лимитом и truncated.
- [x] Reference и migrated SQL runners; migrated предназначен для будущей миграции №3.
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

- [ ] Review №1/№3, SQLAlchemy/Alembic migration и migration cycle.
- [ ] NOAA/FEMA ingestion, GDACS skeleton и bbox/time/type API участника №3.
- [ ] Risk abstraction / route metrics / comparison участника №2.
- [ ] Live freight spatial endpoint и multi-geometry detail контракт с №3.
- [ ] Полный W5 DoD на реальных данных после интеграции.

Synthetic preview закрывает локальную визуальную проверку части №1,
но не подтверждает завершение Week 5 всей командой.
