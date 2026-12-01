# W4: дорожный граф — reference SQL для review

`database/ddl/003_roads.sql` продолжает W2/W3 и реализует словарь domain-model.
Это проект схемы для участника №3; рабочая БД обновляется через Alembic.

## Правила загрузки

- Узлы и рёбра принадлежат `(network_release_id, graph_version)`.
  Составные FK запрещают ссылки между снимками. ID остаются int64 при экспорте в C++.
- Ребро направленное. Обратное направление загружается отдельной строкой только
  при разрешённом проезде. Source key содержит сегмент и направление OSM way.
- Координаты — WGS84, геометрия ребра идёт from → to; длина — конечные метры > 0.
  ETL обязан проверить совпадение концов линии с узлами с явно заданным допуском
  в метрах. SQL CHECK проверяет саму геометрию, но не соседние строки.
- Коннектор ссылается на релиз своей зоны и узел своего снимка. Для маршрута
  выбирать только `status='resolved' AND validated`. Unresolved сохраняет причину
  и не получает фиктивный node ID или нулевую дистанцию.
- Порог привязки и eligible road classes задаёт manifest/config; изменение
  preprocessing или использованных привязок требует новой graph_version.
- Повторная загрузка использует UNIQUE source keys, сохраняет внутренние ID
  и выполняется транзакционно. Использованный snapshot не перезаписывается.

## Индексы

GiST geometry — для viewport/intersection. B-tree from/to — для incident edges
и FK. UNIQUE source indexes начинаются с release/version и обслуживают выборку
снимка. У коннекторов отдельный индекс network/version, поскольку zone-first
UNIQUE не обслуживает такой поиск. Geography nearest-index добавлять вместе
с реализацией nearest-node query и измерениями; сортировка geometry в градусах
не является точной дистанцией в метрах.

## Проверка

В отдельной пустой PostGIS БД из корня проекта:

```sh
psql "$TEST_DATABASE_URL" -X -v ON_ERROR_STOP=1 -f database/tests/reference_roads.sql
```

Runner создаёт W2/W3/W4, выполняет позитивные и негативные проверки, затем ROLLBACK.
Для схемы Alembic используйте вторую пустую PostGIS БД. Минимальная ревизия
`202610200001` (W7) создаёт `core.commodity_mappings`, которую использует общий
fixture грузов. Запускайте SQL до загрузки прикладных данных.

```sh
ALEMBIC_DATABASE_URL="$MIGRATED_DATABASE_URL" alembic upgrade 202610200001
psql "$MIGRATED_DATABASE_URL" -X -v ON_ERROR_STOP=1 -f database/tests/migrated_roads.sql
```

Обе проверки используют явные ID узлов и ребра. Проверки W4 охватывают
геометрию, длины, FK снимка, связь зоны с релизом и состояния коннекторов. Они не подтверждают реальный OSM import, проезжаемость, согласованность
концов линий или производительность.

## Следующая интеграция

№3: review и Alembic upgrade/downgrade/upgrade, OSM preprocessing, контроль концов
линий и реальные данные. №2: согласовать экспорт directed edges в GraphSnapshot.
№1: слои дорог/маршрута и loading/error/empty реализованы на versioned fixture;
инструкция и API adapter — docs/planning/week-4-map.md. Reference GeoJSON query
в database/queries/road_features.sql проверен SQL runner; подключение к API ожидает №3.
