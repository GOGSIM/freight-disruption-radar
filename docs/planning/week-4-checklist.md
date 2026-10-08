# Week 4 — участник №1

Ветка: `week-4`. Основа — изменения W3. Дата проверки: 2026-10-03.

## Подготовлено

- [x] Reference SQL road_nodes, road_edges, zone_connectors.
- [x] GiST geometry и B-tree from/to; составные FK для версии графа и релиза зоны.
- [x] Geometry/range checks, конечные положительные длины, состояния коннекторов.
- [x] Транзакционный runner и 17 негативных сценариев W4.
- [x] Правила загрузки и границы SQL/ETL описаны в database/docs/week-4-roads.md.
- [x] MapLibre road layer + route line layer, переключатели и Fit to data.
- [x] Loading/error/empty/retry и защита от устаревших ответов.
- [x] Versioned fixture дорог, согласованная с CSV dev-mini; подпись synthetic preview.
- [x] API adapter с явной build-конфигурацией; без автоматического mock fallback.
- [x] Reference SQL экспорта road GeoJSON и migrated runner для будущих миграций.
- [x] Инструкция запуска/контракт интеграции: week-4-map.md.

## Командная интеграция (не закрыта локальной реализацией №1)

- [ ] Review схемы с №3, перенос в Alembic и migration cycle.
- [ ] Проверки на реальном региональном OSM graph; endpoint tolerance в ETL.
- [ ] Реальный API consumer и GraphSnapshot export с неизменными edge IDs.
- [ ] Командный browser → FastAPI → pybind11 → C++ → OSM → карта checkpoint.

Подготовлены схема дорожного графа, индексы, проверки геометрии и слои карты.
Для закрытия DB DoD и командной W4 остаются миграции Alembic, загрузка реальных
OSM-данных и подключение API. Сейчас карта проверена на synthetic fixture.

## Проверено 2026-10-03

`reference_roads.sql` выполнен на отдельном временном PostgreSQL 18 / PostGIS
из ранее скачанного Postgres.app, порт 55441. Exit code 0: позитивные проверки,
23 негативных сценария W2, 20 W3 и 17 W4 прошли; завершение — ROLLBACK.
Alembic и реальные OSM-данные этим прогоном не проверялись.

Повторный SQL-прогон после добавления road_features: PASS, включая точную геометрию,
string edge ID и пустую выдачу чужой версии; завершён ROLLBACK.
Frontend: 15 тестов PASS (8 прежних + 7 map), сборка и синтаксические проверки PASS.
Браузер: обе линии отрисованы; отключение route, empty roads, ошибка версии route,
retry и восстановление проверены. Подмены делались только в dist и восстановлены
повторной сборкой. npm install/audit MapLibre 6.11.2: 0 vulnerabilities.
