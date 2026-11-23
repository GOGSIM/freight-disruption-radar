# W17 · Участник №1 · Часть 1: данные, покрытие и передача интерфейсов

Дата: 23 ноября 2026, Europe/Moscow. Исходный SHA: `f9881b4c6a031ec51d0422aeae129f4c806259c5`.
Подготовлены данные и предложения для №2/№3. Совместное согласование остаётся открытым.
Это результат первой части краткого плана MR #69; карта и UI не реализуются до следующих частей.

## Что проверено

34 файла локального checkout побайтово совпадают с Git blobs исходной ветки MR #69
([source-blobs.json](source-blobs.json)). Старый local HEAD не выдаётся за актуальный main:
совпадение проверялось для каждого используемого файла отдельно.
Проверены SHA-256 EU archive и всех пяти файлов его checksum index, размеры графов,
принадлежность концов рёбер, neutral/arrival группы и три контрольных EU endpoint.
Источники адресов просмотрены через веб-поиск; координаты POI имеют отдельные ссылки.
Новые runtime/API/DB файлы не изменены.

## Матрица данных

| Набор | Граф и территория | Аналитика и ограничения |
|---|---|---|
| Демо | `dev-mini-v1`, effective routing release `1` (fallback на manifest.version), 6 узлов, 12 directed edges; extent lat 29.75…29.77, lon −95.40…−95.34 | Учебные потоки и угрозы. ML только в доверенном synthetic routing context; DB MVP не включает ML автоматически |
| Houston | `osm-houston-downtown-20261012`, release `2026101201`; 350 узлов, 529 directed edges; OSM 2026-10-12 | Реальная ограниченная топология. Готовность реальной аналитики не доказана, модель Houston не принята |
| EU | `eu-osm-corridor-20261108-56f41ba47f7c-v2`, release `2026110803`; 148844 states, 162787 transitions, 71257 physical endpoints; OSM 2026-11-08 | Eurostat: 2024, NL→DE перевозки, сообщённые BE, GT01/GT04, а не весь поток NL→DE. Полный analytics bootstrap отдельно; monetary value неизвестна; EU ML недоступен |

EU roads — motorway/trunk и links, статический POC, не городская и не HGV-навигация.
GDACS centroid нельзя отображать как площадь затопления. Routing release и аналитические
freight/hazard releases независимы. Наличие файлов не подтверждает readiness запущенного API.

## Покрытие и отрицательные случаи

В [coverage.geojson](coverage.geojson) два различимых контура для каждого pack:
`declared_search_bbox` и `graph_node_extent`. Ни один не гарантирует достижимость.
Для Демо search bbox предложен по extent учебных узлов, а не взят из реального геокодера.
GeoJSON — [lon, lat]; таблицы координат и API — lat, lon.

| Набор | Заявленный bbox [west,south,east,north] | Фактический extent узлов |
|---|---|---|
| Houston | [-95.377,29.748,-95.365,29.758] | [-95.3769861,29.7488091,-95.371525,29.7570474] |
| EU | [4.3,49.9,8.9,52.0] | [4.2762374,49.8909661,8.9137193,52.0055037] |

Houston имеет дороги только в части заявленного bbox. EU extent выходит за bbox:
нельзя объявлять source bbox точной границей геометрии. Предложение для координатного ввода:
сначала согласованный bbox gate, затем расстояние до допустимого endpoint. При строгом bbox
часть EU узлов за ним останется доступна через прежний node-ID API, но не через координаты;
это явное решение для №3, а не скрытое изменение runtime.

Контрольные пробы (полные IDs и расстояния — в [measurements.json](measurements.json)):

| Точка lat,lon | Ожидание при предлагаемой policy |
|---|---|
| Houston 29.76018,−95.36937 (City Hall) | Вне bbox; отказ. Расстояние 605.30 м |
| Houston 29.758,−95.365 | На включённой границе bbox, но 709.25 м от сети; отказ при 500 м |
| Houston 29.748,−95.377 | На включённой границе bbox, 103.60 м; допустима по расстоянию, путь не гарантирован |
| EU 51.5,5.5 | Внутри bbox, 1387.02 м; отказ при 1000 м |
| EU 50.0,4.4 | Внутри bbox, 8486.78 м; отказ |
| EU 52.000001,6.0 | Вне bbox, хотя snap 448.88 м; решение зависит от принятого bbox gate |
| Демо 29.76,−95.37 | Между учебными узлами, 1472.46 м; не реальный адрес |

## Две адресные пары на территорию

Восемь точек основных пар и дополнительная точка нулевого случая находятся внутри заявленного bbox.
Источники адресов, координат и оговорки записаны отдельно в [address-inputs.json](address-inputs.json).
Это координаты зданий/объектов, не измеренные въезды и не ответы Photon.

| Пара | A → Б | Snap A / Б | Связность A→Б / Б→A |
|---|---|---|---|
| Houston 1 | 1200 Louisiana Street → 1111 Saint Joseph Parkway | 283.80 / 293.17 м | да / нет |
| Houston 2 | 808 Pease Street → 1600 Smith Street | 119.59 / 47.09 м | да / нет |
| EU 1 | Energieweg 2, Rotterdam → Philosophenweg 55, Duisburg | 345.54 / 133.99 м | да / нет |
| EU 2 | Schifferstraße 30 → Philosophenweg 19, Duisburg | 57.15 / 458.49 м | да / да |

Связность проверена обходом directed edges на полном snapshot. Это не shortest path,
не native/API test, не разрешение движения от двери здания до автомагистрали.
При новом выборе candidate нужно заново измерять snap и вычислять маршрут:
геокодер может вернуть другую точку того же объекта. Обратные недостижимые пары полезны
для проверки swap: старую линию нельзя показывать как новый результат.
При повторной проверке исправлена первоначальная пара 808 Pease → 1616 Main:
оба адреса привязывались к одному узлу `6905285054`. Она сохранена отдельно как
`hou-zero` для zero-length regression (нулевой путь, без выдуманной LineString),
а не как один из четырёх основных примеров маршрута. Все основные пары теперь
имеют разные physical endpoints и достижимое прямое направление; скрипт это проверяет.
Для 1616 Main используется адрес: источник названия Holiday Inn исторический,
актуальный бренд не утверждается.

## Предложение №3: endpoint policy

- Houston: начать с 500 м. Все четыре POI основных пар проходят, отрицательная проба 709 м — нет.
- EU: начать с 1000 м. Помимо POI сохраняется контроль Duisburg 508.337 м;
  общий порог 500 м нарушает существующий control. Пробы 1387/8487 м не проходят.
- Демо: предложить 500 м вокруг учебных узлов и явные labels
  «Учебный терминал A» (1; 29.75,−95.40), «Учебный терминал Б» (6; 29.75,−95.34).
  Координаты и синтетический характер labels проверены №1; это не реальные названия.
- Все значения — предложения на небольшой выборке, не production policy.
  Перед внедрением №3 подтверждает thresholds, bbox semantics и отдельную policy version.
- Включить границу bbox и сравнение `distance <= max_snap_distance_m`;
  вычислять по неокруглённому расстоянию, округлять только вывод.
- EU: выбирать neutral origin по ближайшему physical endpoint; destination сохраняет
  весь набор состояний, включая neutral. Tie-break — physical ID; ID передаются строками.
- Проверять pack/version, конечность координат, bbox и расстояние также в прямых
  route/scenario/diagnostics запросах. Не менять прежнюю принадлежность node-ID графу.
- Отделять `outside_coverage`, `snap_distance_exceeded` и недостижимый путь после успешного resolve.
  Точные имена публичных error codes согласуются с существующими drafts №3.

## Предложение №2: интерфейс общей карты

Один владелец map instance — shell. Views не вызывают `new Map`, не удаляют общую карту
и получают один map adapter. Существующие validators `road-map.js` переиспользуются;
его правки и общие layer IDs согласуются с №2 до реализации.

| Операция будущего adapter | Ответственность |
|---|---|
| `createMap({container, config, onStatus})` → adapter с `ready` | Одно создание, конфигурация basemap, наблюдаемая готовность/ошибка |
| `setContext({pack, graphVersion, generation, analyticsIdentity})` | Очистить несовместимые overlays/selection; отклонять устаревшие обновления |
| `installLayers()` | Идемпотентно установить sources/layers после загрузки стиля |
| `updateLayers({context, collections})` | GeoJSON [lon,lat], строковые IDs; route должен совпадать по graph version |
| `clearLayers()`, `setLayerVisibility(name, visible)` | Очистка без нового canvas; выключение не уничтожает данные |
| `fitRoute(geometry, {padding})`, `resize()` | Учитывать sidebar; zero/unreachable не создают вымышленную линию |
| `dispose()` | Только при уничтожении shell: handlers, popup, map и owned resources |

Порядок: basemap → analytic polygons → roads → hazards/closures → baseline/current route
→ endpoints/selection. Точные IDs не переименовывать до consumer review.
View subscriptions и fetch отменяет №2; №1 дополнительно проверяет context/generation
при применении данных. Для аналитических слоёв одной graphVersion недостаточно:
`analyticsIdentity` включает run/release IDs, assignment version, период и фильтры;
№2 задаёт её из аналитического state. Отсутствие/смена identity очищает старые KPI и слои.
После style reload восстанавливаются данные и visibility.
Tile failure сохраняет overlays/таблицы; WebGL failure — отдельное состояние.
Tiles не идут через API proxy. Конфигурация: enabled, tiles/style URL, attribution,
min/max zoom, initial camera; источник общего config согласовать с №2/№3.
Эта таблица — проект интерфейса, не уже доступные JS exports.

## Проверки и воспроизведение

Из корня репозитория:

```sh
python3 docs/planning/week-17-participant-1-part1/verify.py --repo . --check
python3 -m unittest discover -s docs/planning/week-17-participant-1-part1 -p test_verify.py -v

# Необязательно: воспроизвести оба артефакта в отдельных временных файлах
python3 docs/planning/week-17-participant-1-part1/verify.py --repo . --output /tmp/w17-p1-measurements.json --coverage-output /tmp/w17-p1-coverage.geojson
```

Скрипт использует только стандартную библиотеку Python, не сеть, не .env и не БД.
Он отказывает при несовпадении исходных blobs, чтобы новые данные не выдавались за старое evidence.
Проверки действуют и с `python -O`; все текстовые файлы читаются/пишутся в UTF-8.
`--check` сверяет вычисленные measurements и coverage с сохранёнными JSON, ничего не записывает.
Это структурное сравнение JSON; разница форматирования не считается ошибкой.
Проверены 34 source blobs, archive/member SHA-256, три EU control endpoint и
направленная связность четырёх основных адресных пар в обоих направлениях и отдельный нулевой случай.
После правок успешно выполнены полный `--check` под `python -O` и 6 regression tests:
некорректные координаты/duplicate IDs, cross-pack пара, подмена основного пути нулевым,
расхождение сохранённого evidence, отказ при source drift в оптимизированном Python,
соответствие backend handoff измеренным identities/coordinates и policy.
Результаты и числовые пробы записаны в measurements.json; source inputs отделены от результатов.

## Открытые пункты и передача

- [x] Матрица наборов, версии, измеренные extent и labeled GeoJSON.
- [x] По две адресные пары Houston/EU с координатами, источниками и измеренным snap.
- [x] Отрицательные/граничные точки, контроль EU states и предложения thresholds.
- [x] Проект map lifecycle/interface для №2 и проверка учебных labels.
- [ ] №3 подтверждает thresholds/bbox/policy version и выполняет live Photon → resolve → native.
- [ ] №2 подтверждает adapter, store hooks и layer ownership.

Прямой Photon запрос недоступен в текущем окружении (curl TLS send failure); веб-инструмент
также не смог получить JSON endpoint. Не объявляется ни отказом самого сервиса, ни успешным live smoke.
Native/DB/Docker/frontend проверки не запускались: runtime этой частью не изменён.
Три дизайн-референса в данном чате не предоставлены, визуальное совпадение не проверялось.
Материалы публикуются в MR #69; отдельные сообщения участникам не отправлялись.
Первая часть подготовлена со стороны №1, но командное согласование пока не завершено.

## Исправления после повторной проверки

- У Демо исправлен effective routing release: `1` вместо `null`, как в `etl/providers/road_graph.py`.
- Houston 2 больше не сводится к одному узлу; прежний случай сохранён отдельно.
- Устранён обход проверок через `-O`; добавлены UTF-8, валидация каталога,
  воспроизведение coverage и сверка сохранённых результатов.
- Источники адресов и координат различаются по качеству: часть — вторичные каталоги.
  Страница координат Philosophenweg 19 повторно вернула 403; прежнее значение было
  получено из индексированного текста, оно не считается повторно подтверждённым live.
- Контуры остаются bbox/extent, а не точным полигоном пригодной дорожной сети.
  Предложения policy и map API по-прежнему требуют подтверждения №2/№3.

## Передача backend-кандидату Д2 (24 ноября 2026)

Сверено с PR #68 на SHA `4c5fe27de15602c606a90cefc5f3c0e38ed62703`:
`docs/api/geocoding.md` и `backend/app/endpoint_policy.py`.
Это сверка формата по исходному коду, не запуск кандидата и не подтверждение его тестов.

Со стороны данных №1 поддерживаются **500 м Houston / 1000 м EU для изолированного теста**.
Для Демо в тестовом примере — 500 м. Совместное принятие/активация остаётся за №2/№3.
Готовый JSON для `ROUTING_ENDPOINT_POLICIES_JSON` —
[endpoint-policies.test.json](endpoint-policies.test.json). Файл сам ничего не включает;
личный .env, Compose и backend здесь не меняются.

Для тестовой версии `w17-p1-test-bbox-v1` выбираем **строгий включительный source bbox**,
совпадающий с catalog кандидата, затем nearest-endpoint distance. Это консервативная
тестовая граница, не полное покрытие snapshot. EU-узлы за source bbox остаются в графе,
но координатный вход за bbox должен отклоняться даже при snap меньше 1000 м.
ID-only API сохраняет прежнее поведение. Расширение bbox требует отдельного решения
и новой policy version. Все четыре основные пары лежат внутри выбранного bbox.

[resolve-cases.json](resolve-cases.json) содержит четыре основных запроса и отдельный
нулевой случай, optional identity headers и **offline** ожидания. Это входные примеры,
не записанные HTTP-ответы. Для route после resolve передавать исходные coordinates;
не заменять EU destination первым `node_ids`. Payload route остаётся по действующему
контракту №3/№2. Заголовки взяты из кандидата, их принятие UI не утверждается.

Уточнён код ошибки: превышение расстояния — `snap_distance_exceeded`, а не ранее
предложенный `snap_too_far`. Общая оболочка кандидата — HTTP 422 `endpoint_rejected`,
обе стороны в `details.resolution`. Для `outside_coverage` кандидат возвращает null
snap/physical ID; расстояния внешних точек в measurements — только диагностические
offline-измерения, их нельзя сравнивать с HTTP body как ожидаемый response.

Нужно выполнить в отдельной среде №3:
1. Установить явную тестовую policy и включить Photon; проверить identities через capabilities.
2. Найти каждый адрес и явно выбрать candidate. Записать реальные candidate coordinates
   и источники: они могут отличаться от исходных POI в материалах №1.
3. Выполнить resolve и C++ route, затем обратное направление и нулевой случай.
   Ожидания связности относятся к нашим исходным координатам, не ко всем будущим candidates.
4. Проверить отказ Houston 29.758,−95.365 (`snap_distance_exceeded`),
   EU 51.5,5.5 (`snap_distance_exceeded`) и EU 52.000001,6.0 (`outside_coverage`).
5. Зафиксировать SHA, policy version, выбранные coordinates и фактические HTTP outcomes.
   До этого live acceptance остаётся pending.

Отдельное сообщение в PR #68 или участникам не отправлялось. Материалы доступны в MR #69.
