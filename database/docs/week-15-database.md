# Week 15 — База данных, участник №1

## Навигация и источник истины

- [Финальная ER текущего Alembic head](../../docs/er/week-15.md), [Mermaid source](../../docs/er/er-week-15.mmd).
- [Полный словарь полей, типов, default, NULL, constraints, индексов и триггеров](week-15-data-dictionary.md).
- [Машиночитаемый каталог с полными определениями функций](week-15-schema.json).
- [Исполняемое SQL-приложение](../queries/week15-demo.sql).
- [DB performance appendix](week-15-performance.md).

Источник истины — последовательность `migrations/versions`, применённая к пустой PostGIS БД,
а не ранние reference DDL. ER v0 сохранена как исторический проект. Например,
`meta.ingestion_runs` из проекта W1 не установлена миграциями, а impacts теперь привязаны
к `analytics.impact_runs`. Схема `app` из `database/supabase_demo.sql` — отдельная
демонстрационная витрина; она не подменяет доменные meta/core/analytics/ml.

## Семантический словарь

| Сущности | Смысл и границы |
|---|---|
| meta.data_sources, dataset_releases | Источник и неизменяемая идентичность выпуска. External требует provenance (URL, время, SHA-256, размер); synthetic имеет отдельный synthetic_key. Нельзя выдавать synthetic за наблюдения. |
| core.countries, regions | Страна и регион; region code имеет смысл вместе с country и coding_scheme. |
| core.commodities, commodity_mappings, transport_modes | Нормализованные товары/виды транспорта и соответствие кодам источника. Mapping привязан к release; исходный код не является DB ID. |
| core.freight_zones | Зона O-D с геометрией и идентичностью в пределах source release. |
| core.freight_flows | Поток за точный период и release, commodity/mode и O-D. tonnage — тонны. monetary_value без currency_code/price_basis не интерпретируется; NULL означает неизвестно, не ноль. |
| core.road_nodes, road_edges | Направленный граф. ID узла/ребра scoped по network_release_id и graph_version. length_m — полная длина направленного ребра в метрах. Сумма не равна уникальной длине физических дорог. |
| core.zone_connectors | Соединение freight zone с выбранным графом; status/validated/reason отличают пригодный коннектор от отсутствующего. connector_distance_m — метры. |
| core.hazard_types, hazard_events | Тип и событие с provenance, временем и nullable severity. Отсутствующая severity не означает отсутствие опасности. |
| core.hazard_geometries | Несколько геометрий одного события; geometry_method/parameters/confidence описывают происхождение, а не гарантированную точность. |
| analytics.impact_runs, hazard_road_impacts | Версия расчёта, событие, граф, метод и buffer_m (метры); результат хранит полную длину ребра и расстояние до hazard. Перекрытия геометрий не должны дублировать ребро. |
| analytics.od_route_assignments, od_route_edges | Версия назначения O-D маршрута, коннекторы, статус, distance_m; упорядоченная sequence_no последовательность направленных рёбер. Это расчётное назначение, не наблюдение поездки. |
| analytics.route_graph_snapshots | sealed запрещает изменение использованного графа на месте. Нужна новая версия, а не перезапись прежней. |
| analytics.mv_edge_freight_load | Материализованная нагрузка на ребро по графу/assignment/release/периоду/товару. Сумма по всем рёбрам повторно считает поток на каждом участке; это не общий объём перевозок. Refresh явный; автоматический scheduler не реализован. |
| analytics.scenarios, scenario_edge_overrides, scenario_results | Сценарий фиксирует граф, overrides блокировок/риска и отдельные результаты. После публикации сущности неизменяемы; status unreachable — корректный результат, не пустой успешный путь. |
| ml.models, model_runs | Идентичность artifact, feature schema, calibration, threshold и метрики/split manifest. Наличие записи не заменяет проверку качества/approval артефакта. |
| ml.prediction_batches, risk_predictions, prediction_explanations | Batch fingerprint связывает модель/граф/hazard/impact/features; probability в [0,1]. Explanations фиксируют метод, scale и вклад, не являются причинным доказательством. |

Все геометрические типы и SRID проверяются по словарю. Координаты EPSG:4326 —
longitude, latitude в градусах; ввод карты подписан latitude, longitude. Метрические
расстояния spatial-функция считает через geography. NULL и ограничения составных
ключей указаны для каждого поля/таблицы; словарь содержит также deferred constraints
и триггеры, поэтому одной диаграммы недостаточно для оценки допустимой записи.

## SQL-приложение

Из корня checkout после обычного `docker compose up -d --build` по README:

```sh
docker compose exec -T db sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/queries/week15-demo.sql
```

Скрипт работает в read-only repeatable-read транзакции. Он выводит revision,
provenance, направленные графы, freight по несмешиваемым измерениям, hazards,
impact runs, materialized load, scenarios и ML batches. Пустой результат разрешён:
SQL не создаёт вымышленные данные. Непополненное materialized view требует bootstrap
или refresh владельцем данных; скрипт намеренно его не изменяет.

Для фактического вызова spatial-функции сначала выберите реальные DB IDs:

```sql
SELECT id, source_record_id FROM core.hazard_events ORDER BY id;
SELECT DISTINCT network_release_id, graph_version FROM core.road_nodes;
```

В psql задайте `hazard_id`, `network_release_id`, `graph_version` выбранными значениями:

```sql
BEGIN READ ONLY;
SELECT * FROM analytics.affected_roads(:hazard_id, :network_release_id, :'graph_version', 'dwithin', 100);
EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
SELECT * FROM analytics.affected_roads(:hazard_id, :network_release_id, :'graph_version', 'dwithin', 100);
ROLLBACK;
```

Для intersects радиус должен быть 0. Function Scan сам по себе не раскрывает nested
plan; правила измерения и ограничения — в performance appendix. Не используйте ID
hazard release вместо network release: совпадение ID в fixture случайно.

## Обновление и проверка документации

Нужны зависимости проекта, Python 3.11–3.13, PostGIS и переменная DATABASE_URL.
Команды выполняются из корня репозитория, путь/пароль БД задаёт оператор.

```sh
uv sync --all-extras
uv run alembic upgrade head
uv run python scripts/export_db_docs.py --check
```

Миграции выполняйте на выделенной пустой БД для проверки. Exporter сам ничего в БД
не меняет: читает системный каталог в read-only repeatable-read транзакции. Без
`--check` обновляет четыре документа; с `--check` завершится ошибкой при расхождении.
Он не зависит от имени локальной main, не читает строки пользовательских таблиц и
не сохраняет connection string. Формат SQL каталога может различаться между major
версиями PostgreSQL; эталон получен на PostgreSQL 18/PostGIS 3.6 как в Compose.

## UI и приёмка

Карта получила актуальный заголовок без W7, подсказки формата координат и выбора
графа, skip-link к статусу для клавиатуры и атомарное чтение статуса screen reader.
Synthetic/API маркировка, недоступность EU risk и разграничение выбранного hazard
и route context сохранены. Loading/error/empty/retry по-прежнему проверяются W14.

Демонстрация: открыть map.html, перейти Tab к Skip to map status, затем к полям
маршрута; проверить desktop/mobile, выбрать pack, ввести координаты, переключить
слои, проверить пустой граф/ошибку сети и Reload data. Успех тестов адаптера не
заменяет ручную проверку WebGL и screen reader.

DB restore W14 подтверждал схемы meta/core/analytics/ml, а не полный API/ML restore.
Clean clone всей системы и bootstrap_demo.py относятся к №3; общая W15 DoD требует
его совместного прогона. Эти документы не объявляют его выполненным.

## Проверка 17 ноября 2026

Новая БД `week15_docs` создана из template0 в локальном PostGIS 18-3.6 контейнере.
Все десять миграций применились с нуля до `202611160001`. Exporter и `--check`
подтвердили 29 relations и 14 functions. После загрузки synthetic W14 DB fixture
три теста W15 прошли: совпадение каталога/документов, все девять SELECT SQL-приложения,
реальные intersects/dwithin вызовы affected_roads с двумя уникальными рёбрами.
ML-таблицы fixture пусты; успешная SQL-проверка не заявляет ML inference.

Frontend production build успешен; полный набор frontend: 165 passed, 0 skipped.
Readiness/migration tests: 5 passed. Новая миграция не добавлялась, ожидаемый head
не менялся. Новых измерений производительности и полного clean-clone API/ML
прогона в этой проверке нет. Ручной WebGL/screen-reader прогон остаётся в checklist
выше. CI workflow `week15-participant1-db-docs` повторяет clean migration,
catalog check и SQL-тесты с непустым fixture на каждой PR.

## Переносимость кодировок — правка 18 ноября 2026

Exporter и DB-тесты явно читают UTF-8. Генерация пишет UTF-8 с LF, а `--check`
допускает обычный CRLF checkout благодаря нормализации строк при чтении.
Windows job запускает Python 3.12 с `PYTHONUTF8=0`: проверяет `main()` в режимах
`--check`, записи и повторной проверки, включая cp1251 как кодировку по умолчанию
и обнаружение изменённого документа. Для этого теста подключение к БД заменено
сохранённым каталогом; проверка живой PostGIS остаётся в Linux schema-and-sql.
