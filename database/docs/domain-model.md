
# Domain model v0

Статус: Draft, требуется review участника №3.
Владелец: участник №1.
Основание: README, разделы 2, 17 и 18.

## Цель
Хранить воспроизводимые данные о грузопотоках, дорожной сети и опасных
событиях, чтобы оценивать затронутые грузы и сравнивать маршруты.

## Границы схем
- meta: источники, версии данных, запуски загрузки.
- core: нормализованные сущности предметной области.
- analytics: назначения маршрутов, воздействия, сценарии и аналитика.
- ml: модели, запуски, предсказания и объяснения.

## Статус реализации
Это проектирование. Исполняемая схема будет задаваться Alembic-миграциями.

Поток данных:

источник → версия данных → нормализованные записи
грузовая зона отправления → дорожный узел → маршрут → зона назначения
опасное событие → пересечённые дорожные рёбра → затронутые грузопотоки

Грузопоток FAF — это объём перевозок между зонами, а не готовый список дорог.
Связь с дорогами появляется через zone connectors и назначение маршрута.

## Описание таблиц

Статус: черновик для согласования с участником №3.

### 1. meta.data_sources — источники данных

Назначение: хранить информацию об источниках, из которых
проект получает данные. Одна строка — один источник.

Поля:

- id — bigint, обязательное. Внутренний идентификатор, PK.
- code — text, обязательное. Уникальный код источника.
- name — text, обязательное. Читаемое название.
- description — text, необязательное. Описание источника.
- created_at — timestamptz, обязательное. Время регистрации.

Ограничения:

- PRIMARY KEY (id).
- UNIQUE (code).
- code и name не могут быть пустыми или состоять из пробелов.
- Предложение: code хранится в нижнем регистре.

Связи:

- Один источник может иметь несколько версий данных.
- meta.dataset_releases.source_id ссылается на meta.data_sources.id.

Удаление:

- Предложение: запретить удаление источника, пока на него
  ссылаются версии данных. Требуется согласование.

Корректный пример:

- id: 1
- code: dev-mini
- name: Синтетический набор для разработки
- description: Локальные данные для проверки интеграции
- created_at: 2026-09-19T16:00:00Z

Пример синтетический, не запись из работающей БД.

Некорректный пример:

- Добавление второго источника с code = dev-mini.
- Причина: нарушается UNIQUE (code).

Индексы:

- PK и UNIQUE обеспечивают поиск по id и code.
- Дополнительные индексы пока не предлагаются.

Пример использования:

- Получить название источника для отображения происхождения данных.

### 2. meta.dataset_releases — версии данных

Назначение: идентифицировать конкретную версию входных данных и её происхождение.
Статус: предложенное исправление замечания GOGSIM; требуется review до миграций.

Режим external — один неизменяемый внешний файл/архив с полным provenance.
Режим synthetic — локальный версионируемый fixture pack без обязательной загрузки
из сети. Режим задаётся доверенной конфигурацией ingestion/manifest, а не используется
для обхода проверок внешних данных. Разные source kinds допустимы только явно.

| Поле | Тип | NULL допустим | Значение |
|---|---|---|---|
| id | bigint | нет | PK |
| source_id | bigint | нет | FK meta.data_sources.id |
| provenance_kind | text | нет | external / synthetic |
| upstream_version | text | нет | Версия источника |
| synthetic_key | text | только external | Стабильный ключ fixture pack/release |
| retrieved_at | timestamptz | только synthetic | Фактическое время получения, не выдумывать |
| source_url | text | только synthetic | Фактический адрес происхождения |
| sha256 | text | только synthetic | Checksum реального артефакта |
| file_size | bigint | только synthetic | Размер того же артефакта в байтах |
| spatial_scope | text | нет | Территориальный охват |
| temporal_scope | text | нет | Временной охват; synthetic может быть bootstrap-only |
| schema_version | text | нет | Версия нормализованного входного контракта loader |

Ограничения:

- PK(id), FK(source_id), provenance_kind IN ('external','synthetic').
- external: retrieved_at, source_url, sha256, file_size NOT NULL; synthetic_key IS NULL.
- synthetic: synthetic_key NOT NULL и непустой; четыре provenance-поля выше могут
  оставаться NULL. NULL означает отсутствие сведений, а не нулевой размер или checksum.
- Если file_size указан: >=0. Если sha256 указан: 64 hex-символа нижнего регистра.
- sha256 и file_size либо оба NULL, либо оба заполнены для одного артефакта.
- Любое заполненное текстовое поле непустое после trim.
- Все timestamps timezone-aware. started_at загрузки не заменяет retrieved_at релиза.

Предложение W1 (не реализовано текущей миграцией №3): два частичных уникальных индекса:

- UNIQUE(source_id, upstream_version, sha256) WHERE provenance_kind='external'.
- UNIQUE(source_id, synthetic_key) WHERE provenance_kind='synthetic'.

Обычный UNIQUE с nullable sha256 не защищает synthetic от повторов, поэтому ключи
разделены. synthetic_key включает pack name/version и source id/upstream version.
Формат совпадает с `etl.providers.faf.synthetic_release_key`: `[pack_name, str(pack_version), pack_type, [[source_id, upstream_version], ...]]`.
Пары источников идут в порядке manifest.sources, без сортировки. Сериализация —
`json.dumps(..., separators=(",", ":"))` (без пробелов, с default ensure_ascii=True). Изменение содержимого fixture требует повышения pack version.
Ключ версии не является checksum и не доказывает идентичность произвольных файлов.
При неизменном ключе, но других metadata loader сообщает version conflict, не
переписывает существующий релиз. Обнаружение произвольной правки содержимого при
том же manifest требует отдельной проверки Git/fixture hashes перед ingest.

Пример dev-mini из действующего manifest:

- source_id: FK на data_sources.code = synthetic (создать/найти источник явно).
- provenance_kind: synthetic.
- upstream_version: local-v1.
- synthetic_key: ["dev-mini","1","synthetic",[["synthetic","local-v1"]]] (текстовая каноническая JSON-запись).
- retrieved_at, source_url, sha256, file_size: NULL.
- spatial_scope и temporal_scope: bootstrap-only.
- schema_version: dev-mini-loader-v1 — предложенная явная константа seed adapter,
  а не выдуманная версия поставщика; закрепить в контракте №3.

Отсутствие retrieved_at/file_size и явные url:null/sha256:null в manifest поэтому
допустимы для synthetic seed без фиктивных значений. Внешний релиз с такими же
пропусками должен отклоняться. Никакого DEFAULT now() для неизвестного retrieved_at.

Удаление: RESTRICT при наличии связанных данных. Входной release и его содержимое
неизменяемы; ingestion_runs хранит отдельные попытки загрузки.
Индексы: PK, два частичных UNIQUE и общий индекс source_id для поиска обоих режимов.
Потребитель: provenance UI, ETL repeatability, выбор точных входов расчёта.

Негативные сценарии: внешний релиз без checksum; synthetic без synthetic_key;
повтор того же synthetic_key; отрицательный размер; несуществующий source_id.
Позитивный сценарий: текущий dev-mini manifest с NULL provenance принимается seed
adapter, повторная загрузка использует тот же release. Это спецификация будущих
проверок, не утверждение о выполненных DB-тестах.

Открытый вопрос: формат многофайлового external release требует отдельного решения;
synthetic nullable case не распространяется на внешний ETL автоматически.

### 3. core.countries — страны

Назначение: хранить единый справочник стран для разных поставщиков данных.
Одна строка — одна страна. Например, регион ссылается на страну по country_id,
а не хранит её название повторно в каждой записи.

Статус: предложение для review участника №3.

Поля:

- id — bigint, обязательное. Внутренний идентификатор, PK.
- code — text, обязательное. Канонический двухбуквенный код страны.
- name — text, обязательное. Читаемое название страны.

Ограничения:

- PRIMARY KEY (id).
- UNIQUE (code).
- code содержит две заглавные латинские буквы.
- name не может быть пустым или состоять из пробелов.
- Формат из двух букв не доказывает существование страны: значения должны
  загружаться из согласованного справочника.

Связи:

- Одна страна может иметь несколько регионов.
- core.regions.country_id ссылается на core.countries.id.

Удаление:

- Предложение: запрещать удаление страны, пока на неё ссылаются регионы
  или другие записи. Не удалять связанные данные каскадом.

Корректный пример — синтетическая запись:

- id: 1
- code: US
- name: Соединённые Штаты Америки

Некорректные примеры:

- Вторая строка с code = US: нарушение UNIQUE.
- code = USA: не соответствует выбранному двухбуквенному формату.

Индексы:

- PK и UNIQUE обеспечивают поиск по id и code.
- Дополнительные индексы для небольшого справочника пока не предлагаются.

Пример использования:

- Получить страну выбранного региона и сформировать список стран для фильтра.

Открытые вопросы:

- Какой справочник является источником кодов и как фиксируется его версия?
- Какой язык используется для name? Нужна ли локализация в будущем?

### 4. core.regions — регионы

Назначение: хранить регионы страны с указанием системы кодирования.
Одна строка — регион в определённой системе кодирования. Модель не должна
предполагать, что любой регион — это штат США.

Статус: предложение для review участника №3.

Поля:

- id — bigint, обязательное. Внутренний идентификатор, PK.
- country_id — bigint, обязательное. FK → core.countries.id.
- coding_scheme — text, обязательное. Название системы кодирования.
- code — text, обязательное. Код региона внутри указанной системы.
- name — text, обязательное. Читаемое название региона.

Ограничения:

- PRIMARY KEY (id).
- country_id должен ссылаться на существующую страну.
- UNIQUE (country_id, coding_scheme, code).
- coding_scheme, code и name не могут быть пустыми или состоять из пробелов.
- code хранится как text, чтобы не терять ведущие нули.

Смысл составного UNIQUE:

- Код 01 может существовать в разных странах или системах кодирования.
- Два региона с одинаковыми country_id, coding_scheme и code недопустимы.

Связи:

- Каждый регион в этом черновике принадлежит одной стране.
- Грузовая зона не равна региону: она может иметь другие границы.
  Связь freight_zones с регионами требует отдельного проектирования и не должна
  автоматически предполагать одну зону на регион.

Удаление:

- Предложение: запрещать удаление используемого региона, если на него ссылаются
  другие таблицы. Изменения границ и классификаций требуют правил версионирования.

Корректные примеры — синтетические, не официальные региональные коды:

- id: 10; country_id: 1; coding_scheme: demo-v1; code: 01; name: Учебный регион A.
- id: 11; country_id: 1; coding_scheme: demo-v2; code: 01; name: Учебный регион B.
- Обе записи допустимы: coding_scheme различается, страна с id = 1 существует.

Некорректные примеры:

- Ещё одна запись country_id = 1, coding_scheme = demo-v1, code = 01:
  нарушение составного UNIQUE.
- Регион с несуществующим country_id: нарушение FK.

Индексы:

- PK обеспечивает поиск по id.
- Индекс UNIQUE начинается с country_id и подходит для выборки регионов страны.
- Дополнительные индексы добавляются под фактические запросы.

Пример использования:

- После выбора страны получить доступные регионы нужной системы кодирования.

Открытые вопросы:

- Нужна ли иерархия регионов, например страна → область → район?
- Где хранить геометрию, её релиз и историю изменений границ?
- Как сопоставлять один регион в разных классификациях?

### 5. core.commodities — категории грузов

Назначение: хранить общие для проекта категории грузов. Одна строка — одна
каноническая категория. Коды разных поставщиков сопоставляются с ней отдельно.

Статус: предложение для review участника №3.

Поля:

- id — bigint, обязательное. Внутренний идентификатор, PK.
- code — text, обязательное. Уникальный внутренний код категории.
- name — text, обязательное. Читаемое название категории.
- description — text, необязательное. Пояснение состава категории.

Ограничения:

- PRIMARY KEY (id).
- UNIQUE (code).
- code и name не могут быть пустыми или состоять из пробелов.
- Предложение: внутренние коды хранить в нижнем регистре.
- Не использовать код FAF или Eurostat как универсальный внутренний идентификатор.

Связи:

- В дальнейшем freight_flows будет ссылаться на категорию груза.
- core.commodity_mappings будет связывать коды классификаций поставщиков
  с каноническими категориями. Поля и правила такого сопоставления ещё предстоит
  определить; нельзя предполагать, что любые классификации совпадают один к одному.

Удаление:

- Предложение: запрещать удаление категории, которая используется в грузопотоках
  или mappings. Смена классификации требует явного решения о версии и пересчёте.

Корректный пример — синтетическая категория, не утверждённый справочник:

- id: 1
- code: demo_food
- name: Учебная категория пищевых грузов
- description: Синтетическая категория для dev-mini

Некорректные примеры:

- Вторая строка с code = demo_food: нарушение UNIQUE.
- Пустое name: нарушение обязательности содержательного названия.

Индексы:

- PK и UNIQUE обеспечивают поиск по id и code.
- Дополнительные индексы пока не предлагаются.

Пример использования:

- Сгруппировать грузопотоки по каноническим категориям для диаграммы.
- Показать названия категорий вместо исходных кодов поставщика.

Открытые вопросы:

- Кто утверждает канонический список категорий и его версию?
- Как обрабатывать исходный код, для которого пока нет mapping?
- Как исключить двойной подсчёт при сопоставлении одной исходной категории
  с несколькими каноническими категориями?

### 6. core.transport_modes — виды транспорта

Канонические виды перевозок.

| Поле | Тип | Правило |
|---|---|---|
| id | bigint | PK |
| code | text | UNIQUE, например road |
| name | text | непустое |

Ограничения и качество: code/name непустые. Только road участвует в текущем автомобильном routing.

Потребитель и индексы: Фильтр грузопотоков; достаточно индекса UNIQUE(code).


Связи: один вид транспорта используется многими freight_flows через transport_mode_id.
Удаление используемого mode запрещено (RESTRICT). Пример: code=road,
name=Автомобильные перевозки. Пустое имя и повтор code=road отклоняются.
В dev-mini mode отсутствует в CSV: seed adapter явно задаёт road для этого pack,
не делает такое предположение для всех будущих внешних источников.

## Расширение W1: зоны, граф, события и маршруты

Статус: proposed для review №3 и №2. Это дизайн, не выполненные миграции.
Все поля обязательны, кроме помеченных NULL. Все текстовые ключи непустые.
Время — UTC/timestamptz; distance — метры; geometry — EPSG:4326.
Удаление записей по FK по умолчанию RESTRICT; очистка derived-данных — отдельная
транзакционная операция, не каскадное удаление источников.

### meta.ingestion_runs

Одна попытка загрузки конкретного релиза.

| Поле | Тип | Правило |
|---|---|---|
| id | bigint | PK |
| release_id | bigint | FK meta.dataset_releases.id |
| status | text | queued/running/succeeded/failed |
| started_at | timestamptz | NULL до старта |
| finished_at | timestamptz | NULL до завершения |
| error_message | text | NULL, без секретов |

Ограничения и качество: finished_at >= started_at; terminal status требует времени завершения. Повтор создаёт новый run, но не новый release.

Потребитель и индексы: История загрузки и диагностика ETL; индекс (release_id, started_at).

### core.freight_zones

Грузовая зона в версии исходного набора; это не административный регион.

| Поле | Тип | Правило |
|---|---|---|
| id | bigint | PK |
| source_release_id | bigint | FK meta.dataset_releases.id |
| source_record_id | text | исходный код зоны |
| name | text | непустое |
| geom | geometry(MultiPolygon,4326) | валидная непустая геометрия |

Ограничения и качество: UNIQUE(source_release_id, source_record_id). Нет обязательного region_id: зона может пересекать несколько регионов и стран. Spatial сопоставление отдельно.

Потребитель и индексы: Карта и построение connectors; GiST(geom).

### core.commodity_mappings

Сопоставление категории поставщика с канонической категорией в конкретном релизе.

| Поле | Тип | Правило |
|---|---|---|
| id | bigint | PK |
| source_release_id | bigint | FK meta.dataset_releases.id |
| coding_scheme | text | непустое |
| source_code | text | непустое |
| commodity_id | bigint | FK core.commodities.id |

Ограничения и качество: UNIQUE(source_release_id, coding_scheme, source_code). MVP: один исходный код -> одна категория; несколько исходных кодов могут вести в одну. Mapping с распределением веса требует отдельного решения. Неизвестный код уходит в quarantine, не теряется.

Потребитель и индексы: Нормализация ETL; индекс UNIQUE для lookup и индекс commodity_id для поиска зависимостей.

### core.freight_flows

Один нормализованный O-D поток одной категории, вида транспорта и периода.

| Поле | Тип | Правило |
|---|---|---|
| id | bigint | PK |
| source_release_id | bigint | FK meta.dataset_releases.id |
| source_record_id | text | стабильный ключ записи ETL |
| origin_zone_id | bigint | FK core.freight_zones.id |
| destination_zone_id | bigint | FK core.freight_zones.id |
| commodity_id | bigint | FK core.commodities.id |
| transport_mode_id | bigint | FK core.transport_modes.id |
| period_start | date | включительно |
| period_end | date | исключительно |
| tonnage | numeric | метрические тонны, >=0 |
| monetary_value | numeric | NULL или >=0 |
| currency_code | text | NULL при неизвестной стоимости |
| price_basis | text | NULL при неизвестной стоимости; база цен |

Ограничения и качество: UNIQUE(source_release_id, source_record_id); period_end > period_start. Стоимость известна только вместе с currency_code и price_basis. Без конвертации нельзя суммировать разные валюты/базы цен. Origin=destination допустим. Release для flows и release для зон могут различаться, но должны быть зафиксированы manifest.

Потребитель и индексы: Freight summary; индекс (origin_zone_id,destination_zone_id), затем индексы фильтров только по измерениям.

### core.road_nodes

Дорожный узел конкретного снимка графа.

| Поле | Тип | Правило |
|---|---|---|
| id | bigint | PK, внутренний int64 |
| network_release_id | bigint | FK meta.dataset_releases.id |
| graph_version | text | версия preprocessing |
| source_record_id | text | исходный ID узла |
| geom | geometry(Point,4326) | непустая |

Ограничения и качество: UNIQUE(network_release_id,graph_version,source_record_id); UNIQUE(id,network_release_id,graph_version) для составных FK. Один и тот же OSM ID в разных снимках не означает один внутренний ID.

Потребитель и индексы: Graph loader, ближайший узел; GiST(geom), для meter nearest query — обоснованный GiST geography expression при реализации.

### core.road_edges

Направленное дорожное ребро; обратное направление — другая запись.

| Поле | Тип | Правило |
|---|---|---|
| id | bigint | PK; равен C++ EdgeId |
| network_release_id | bigint | FK meta.dataset_releases.id |
| graph_version | text | версия preprocessing |
| source_record_id | text | ключ сегмента и направления, не только OSM way ID |
| from_node_id | bigint | FK core.road_nodes.id |
| to_node_id | bigint | FK core.road_nodes.id |
| road_class | text | для eligible classes |
| length_m | double precision | конечное число >0, метры |
| geom | geometry(LineString,4326) | порядок from -> to |

Ограничения и качество: UNIQUE(network_release_id,graph_version,source_record_id); UNIQUE(id,network_release_id,graph_version). Составные FK для обоих узлов требуют тот же network_release_id и graph_version. Геометрия должна начинаться/заканчиваться у соответствующих узлов (tolerance фиксируется ETL). Базовый граф неизменяемый.

Потребитель и индексы: Загрузка графа и spatial impact; индекс (network_release_id,graph_version), индексы endpoint IDs и GiST(geom).

### core.zone_connectors

Результат привязки одной зоны к узлу одного снимка графа.

| Поле | Тип | Правило |
|---|---|---|
| id | bigint | PK |
| zone_id | bigint | FK core.freight_zones.id |
| network_release_id | bigint | FK meta.dataset_releases.id |
| graph_version | text | версия графа |
| road_node_id | bigint | NULL; FK core.road_nodes.id |
| source_release_id | bigint | FK meta.dataset_releases.id; релиз геометрии зоны |
| method | text | point_on_surface_nearest/manual |
| connector_distance_m | double precision | NULL или конечное >=0 |
| status | text | resolved/unresolved |
| validated | boolean | явный флаг проверки |
| reason | text | NULL только при отсутствии проблемы |

Ограничения и качество: UNIQUE(zone_id,network_release_id,graph_version). Составной FK узла проверяет снимок графа; source_release_id совпадает с релизом зоны через составной FK. Resolved требует node/distance; unresolved требует NULL node/distance, reason и validated=false. Для маршрута нужен resolved AND validated. Изменение привязки после использования -> новая graph_version.

Потребитель и индексы: Поиск коннекторов O-D; UNIQUE lookup. Threshold и eligible classes фиксируются config/manifest.

### core.hazard_types

Канонический тип опасного события.

| Поле | Тип | Правило |
|---|---|---|
| id | bigint | PK |
| code | text | UNIQUE |
| name | text | непустое |

Ограничения и качество: Непустые code/name, mapping исходных типов на канонические согласуется с №3.

Потребитель и индексы: Фильтр событий; UNIQUE(code).

### core.hazard_events

Версия события из определённого источника.

| Поле | Тип | Правило |
|---|---|---|
| id | bigint | PK |
| source_release_id | bigint | FK meta.dataset_releases.id |
| source_record_id | text | исходный ID |
| hazard_type_id | bigint | FK core.hazard_types.id |
| start_at | timestamptz | начало UTC |
| end_at | timestamptz | NULL для неизвестного окончания |
| severity | double precision | NULL либо конечное [0,1] |

Ограничения и качество: UNIQUE(source_release_id,source_record_id). end_at >= start_at. Severity — характеристика события, не ML probability; не подменять ей edge risk. События разных источников не объединяются молча.

Потребитель и индексы: Фильтр по времени/типу; индекс (hazard_type_id,start_at), дополнительные по плану запроса.

### core.hazard_geometries

Одна из геометрий воздействия события с методом и уверенностью.

| Поле | Тип | Правило |
|---|---|---|
| id | bigint | PK |
| hazard_id | bigint | FK core.hazard_events.id |
| geometry_key | text | стабильный ключ части/метода |
| source_release_id | bigint | FK meta.dataset_releases.id; provenance геометрии |
| geom | geometry(Geometry,4326) | валидная непустая Point/LineString/MultiPolygon |
| geometry_method | text | source/fixture/buffer и параметры по контракту |
| geometry_parameters | jsonb | object; для buffer обязательный radius_m >0 |
| confidence | double precision | конечное [0,1] |

Ограничения и качество: UNIQUE(hazard_id,geometry_key). Геометрии одного события объединяются при поиске impacted edges; один edge нельзя учитывать несколько раз. Точка без явного буфера не изображается как площадь воздействия.

Потребитель и индексы: BBox карта и spatial impact; GiST(geom), UNIQUE покрывает
hazard_id; отдельный индекс source_release_id. Детальный W5 reference design и
границы SQL/ETL: [week-5-hazards.md](week-5-hazards.md). Уточнения provenance/parameters
подготовлены для review №3; фактическая схема появится через Alembic.

### analytics.od_route_assignments

Один baseline маршрут уникальной пары зон в данном графе и connector configuration.

| Поле | Тип | Правило |
|---|---|---|
| id | bigint | PK |
| origin_zone_id | bigint | FK core.freight_zones.id |
| destination_zone_id | bigint | FK core.freight_zones.id |
| network_release_id | bigint | FK meta.dataset_releases.id |
| graph_version | text | версия графа и connectors |
| origin_connector_id | bigint | FK core.zone_connectors.id |
| destination_connector_id | bigint | FK core.zone_connectors.id |
| assignment_version | text | версия алгоритма, настроек и tie-break |
| status | text | ok/unreachable/unresolved |
| distance_m | double precision | NULL или конечное >=0 |
| computed_at | timestamptz | UTC |

Ограничения и качество: UNIQUE(origin_zone_id,destination_zone_id,network_release_id,graph_version,assignment_version). FK коннекторов должны также проверять zone_id и снимок графа. Нет commodity_id: маршрут разделяется всеми flows той же O-D. status=ok требует resolved/validated connectors; failed statuses имеют NULL distance и 0 route edges.

Потребитель и индексы: Привязка flows к baseline, exposure; составной UNIQUE и индексы FK коннекторов.

### analytics.od_route_edges

Позиция направленного ребра в маршруте.

| Поле | Тип | Правило |
|---|---|---|
| assignment_id | bigint | PK part 1; FK analytics.od_route_assignments.id |
| sequence_no | integer | PK part 2; >=0 |
| edge_id | bigint | FK core.road_edges.id |

Ограничения и качество: PK(assignment_id,sequence_no), позиции непрерывны от 0. Edge должен принадлежать графу assignment; соседние edges связны, первая/последняя вершины совпадают с connector nodes. Это межтабличная проверка ETL/constraint trigger, не обычный CHECK. Повтор edge на разных позициях допустим; exposure дедуплицирует flow.

Потребитель и индексы: Геометрия по порядку, impacted assignments; индекс edge_id.

### analytics.hazard_road_impacts

Факт воздействия одного события на одно ребро при фиксированном методе расчёта.

| Поле | Тип | Правило |
|---|---|---|
| hazard_id | bigint | PK part 1; FK core.hazard_events.id |
| edge_id | bigint | PK part 2; FK core.road_edges.id |
| impact_version | text | PK part 3; версия метода/параметров |
| method | text | intersects/dwithin |
| buffer_m | double precision | конечное >=0; 0 для intersects |
| computed_at | timestamptz | UTC |

Ограничения и качество: PK(hazard_id,edge_id,impact_version). Не дублировать воздействие от нескольких geometries. Метод и buffer фиксированы для impact_version. Exposure выбирает ровно одну версию, не суммирует версии.

Потребитель и индексы: Affected roads и exposure; PK по hazard, отдельный индекс edge_id.


## Составные FK и исполняемые проверки

Для composite FK нужны соответствующие UNIQUE у родителей:

- freight_zones: UNIQUE(id,source_release_id).
- road_nodes и road_edges: UNIQUE(id,network_release_id,graph_version).
- zone_connectors: UNIQUE(id,zone_id,network_release_id,graph_version).

zone_connectors(zone_id,source_release_id) ссылается на freight_zones(id,source_release_id).
Для road_node_id=NULL composite FK допускает отсутствие node только в unresolved;
CHECK состояния исключает partially resolved запись.
Каждый assignment connector FK включает connector ID, соответствующий zone ID,
network_release_id и graph_version.

Связность route_edges, совпадение графа, сумма distance_m и validated connectors
проверяются loader в транзакции и при необходимости deferred constraint trigger.
Обычный CHECK не читает соседние строки/таблицы. Успешный пустой путь допустим только
при совпадающих connector nodes и distance_m=0. Для непустого пути расстояние равно
сумме length_m в пределах согласованной численной погрешности.

Для geometry: NOT NULL, NOT ST_IsEmpty, ST_IsValid, фиксированный SRID/тип;
точки и линии должны иметь допустимые lon/lat. NaN/Infinity численных метрик запрещены.
Внешние плохие записи отклоняются/карантинируются с причиной, не чинятся незаметно.

## Стартовая миграция и W1 scope

Начальная задача включает шесть таблиц: data_sources, dataset_releases, countries,
regions, commodities, transport_modes. Все шесть должны участвовать в review первой
миграции. Расширенные сущности W1 задают последующий дизайн; это не требование
включить все 19 таблиц в один migration revision.

## Что сейчас реализовано в W2

За основу взята миграция участника №3 `202609250001`.
[SQL для проверки](../ddl/001_foundation.sql) повторяет эту миграцию.
Часть предложений W1 выше пока не реализована.

Создаются meta/core, а analytics/ml оставлены на потом. ID выдаются через BIGSERIAL.
Удаление связанных родителей запрещено (RESTRICT), при изменении ID действует
NO ACTION. Текст проверяется через btrim. Для description отдельного CHECK нет.
Коды commodities должны быть в нижнем регистре.

У dataset_releases сейчас UNIQUE(source_id,provenance_kind,upstream_version,synthetic_key).
Двух частичных индексов из первого предложения нет. Отдельный индекс source_id
тоже не добавлен. При synthetic_key=NULL внешние релизы могут дублироваться — это
нужно обсудить с №3. После добавления road с ID 1 также нужно проверить счётчик ID.

Подробнее о проверках и оставшихся вопросах: [описание SQL](../ddl/README.md).
