# W5: hazards — дизайн участника №1

Структура установленной схемы — в [словаре данных](week-15-data-dictionary.md); исполняемая история — в Alembic.
Статус: reference design для review с №3. Исполняемая история схемы — Alembic.
`004_hazards.sql` не нужно запускать в рабочей/общей БД.

## Модель

`hazard_types` задаёт канонические типы, `hazard_events` — записи определённого
релиза источника, `hazard_geometries` — одну или несколько геометрий события.
Событие без геометрии допускается: отсутствие координат не означает (0,0).
В пространственную выдачу оно не попадёт, но останется доступно для аудита загрузки.

ID — bigint identity. Повторная загрузка одной записи определяется по
`(source_release_id, source_record_id)`, части геометрии — по `(hazard_id, geometry_key)`.
Одинаковый upstream ID в разных релизах допустим. События NOAA/FEMA/GDACS
не объединяются по совпадению даты/координат. Taxonomy mapping согласуется с №3;
DDL не заполняет справочник неподтверждённым полным списком типов.

Время — конечные `timestamptz`; окончание может быть NULL или равно началу.
`severity` может быть NULL, иначе конечное [0,1]. Это характеристика события.
`confidence` обязателен и лежит в [0,1]; оценивает геометрию, а не вероятность
разрушения дороги или ML risk. Нулевой confidence допустим и не подменяется единицей.

## Geometry и provenance

Хранение: 2D EPSG:4326, непустые валидные Point / LineString / MultiPolygon,
координаты в диапазоне longitude/latitude. Polygon преобразуется ETL через
`ST_Multi`; произвольные GeometryCollection требуют явной нормализации.
Невалидная геометрия отклоняется; её автоматическое исправление требует записи
метода/версии преобразования. Проверка SRID сама по себе не подтверждает правильность CRS.

| Метод | Смысл и обязательные сведения |
|---|---|
| `source` | Геометрия поставщика; release фиксирует источник/версию |
| `fixture` | Искусственный пример; ETL обязан выбирать synthetic release |
| `buffer` | Явно вычисленная MultiPolygon; `geometry_parameters.radius_m` — JSON number >0, метры |

`geometry_parameters` всегда JSON object. Для buffer ETL также записывает алгоритм,
версию преобразования, исходную geometry/record key и использованный CRS либо geography.
Расчёт радиуса в градусах запрещён README. DDL проверяет структуру и радиус,
но не доказывает, что сохранённый polygon действительно вычислен этим алгоритмом.

Provenance события: `hazard_events.source_release_id → meta.dataset_releases → data_sources`.
Provenance геометрии: отдельный обязательный `hazard_geometries.source_release_id`.
Он может совпадать с event release или указывать, например, на релиз административных
границ. Это уточнение первоначального domain draft для review, а не изменение REST API.
Исходные URL/checksum/retrieved_at остаются в meta; фиктивные checksum не добавляются.
Удаление используемых типов, событий и релизов запрещено FK RESTRICT.

## Индексы и запрос

GiST(geom) обслуживает bbox + точное ST_Intersects. UNIQUE(hazard_id,geometry_key)
уже покрывает lookup геометрий события. B-tree (hazard_type_id,start_at) и start_at
покрывают варианты фильтрации времени; source_release_id покрыт UNIQUE событий.
Для provenance геометрии предусмотрен индекс source_release_id. План запроса на
реальных данных и дополнительные индексы проверяются отдельно.

`database/queries/hazard_features.sql` — параметризованный reference export:
release IDs выбранного pack, west/south/east/north, inclusive UTC from/to, nullable type.
Временной фильтр проверяет пересечение интервалов, а не только start_at внутри окна.
NULL end означает неизвестное окончание и включается консервативно.
Событие на границе времени или bbox включается. Antimeridian bbox нужно разбивать
на два запроса и дедуплицировать по geometry ID; west > east здесь не поддерживается.
Сервер до выполнения обязан валидировать конечность/порядок границ, UTC и release scope.

Экспорт возвращает максимум 1000 **геометрий**, `truncated=true` при превышении.
Пустая выдача — `features: []`. Bigint передаются строками. Несколько частей одного
события не означают несколько событий. Этот GeoJSON export — предложение для №3;
текущая карта использует существующие REST list/detail, описанные в [OpenAPI](../../contracts/openapi-v1.json).
Нельзя подавать этот FeatureCollection напрямую в текущий list adapter.

## Проверки и передача №3

Из корня проекта, только для отдельной disposable БД:

```sh
psql "$TEST_DATABASE_URL" -X -v ON_ERROR_STOP=1 -f database/tests/reference_hazards.sql
```

Runner создаёт PostGIS/W2/W5 внутри транзакции, выполняет W2 и W5 assertions,
завершается ROLLBACK. Проверены ошибки FK/UNIQUE/CHECK, NaN/Infinity, интервалы,
геометрия, параметры буфера, provenance, bbox/time/type/release, лимит и GiST.

После согласования и переноса №3 в SQLAlchemy/Alembic:

```sh
psql "$TEST_DATABASE_URL" -X -v ON_ERROR_STOP=1 -f database/tests/migrated_hazards.sql
```

Этот runner не создаёт таблицы. Затем нужен upgrade → downgrade → upgrade на
пустой БД, review №1/№3 и тест ETL-idempotency. Общую demo-БД использовать нельзя:
транзакция не откатывает изменения sequence. NOAA/FEMA ingest и GDACS adapter — №3;
spatial impacts и подсчёт affected freight относятся к W6.

## Исправления ревью 2026-10-14

Миграция `202610140001` создаёт hazard-таблицы после W4; downgrade удаляет
геометрии, события и типы в обратном порядке зависимостей. SQL в миграции
зафиксирован отдельно от изменяемого reference DDL.

Поддерживаются provider methods: `bbox`, `source-geojson`,
`designated-area-centroid`, `designated-area-centroids`, а также `source`,
`fixture`, `buffer`. Geometry принимает Point, MultiPoint, LineString,
Polygon, MultiPolygon. Для buffer по-прежнему требуется MultiPolygon и
положительный radius_m. MultiPoint отображается точечным слоем MapLibre.

Миграция и reference/migrated SQL проверены на отдельном PostgreSQL/PostGIS.
Совместимость vocabulary и геометрий не означает готовый импорт в core:
интеграцию ETL/API и SQLAlchemy metadata необходимо согласовать с №3.
