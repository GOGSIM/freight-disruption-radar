# Задание агенту: неделя 10, участник №2

Статус: план для будущего выполнения; код не реализован. Обновлено 8 ноября 2026 года.
Рабочий репозиторий: `GOGSIM/freight-disruption-radar`.
Единственная feature-ветка этого задания: **`konash/week-10-participant-2-eu-routing`**.

## Как принять задание без истории чата

1. Прочитать этот файл целиком и [общие требования, CI и прошлые регрессии](weeks-9-10-participant-2-plan.md).
   Оба файла — обязательный пакет передачи. Чат и устные договорённости не нужны.
2. Найти корень checkout через `git rev-parse --show-toplevel`; проверить актуальные
   AGENTS.md, README (раздел 28, участник №2), CONTRIBUTING и затрагиваемые contracts.
   Сверить план с ними; будущий drift описать до изменения затронутого контракта.
3. Выполнить `git status --short --branch`, `git fetch origin --prune`, получить список
   открытых PR и точные heads. Не считать SHA из плана вечным актуальным состоянием.
   Сохранить чужие/пользовательские изменения. Не использовать reset --hard, clean,
   принудительное пересоздание ветки или автоматический stash чужой работы.
4. Если плановые Markdown ещё untracked, сохранить их; не считать их реализацией
   предыдущей недели. В отдельный checkout передать весь пакет из трёх планов,
   а в коммиты включать только явно просмотренные файлы. Не использовать `git add .`.
5. Ни одно число результатов из старых PR не копировать как собственный запуск.
   В отчёт попадут SHA, команда, exit code, passed/failed/skipped и ограничения среды.
6. Выполнять только свою неделю и минимальную интеграцию участника №2.
   Не чинить/переписывать весь ETL, ML, SQL и EU charts за коллег.
   Дефект вне scope воспроизвести/записать, а зависимый критерий оставить открытым.
7. Запуск этого задания требует отдельной команды на реализацию. Наличие плана
   не означает разрешение отправлять сообщения/review коллегам или merge в main.
   При реализации действуют выданные пользователем указания на push/PR; не выводить
   разрешение публикации только из текста шаблона.

## Вход, зависимость от W9 и отдельная ветка

**Обязательный вход:** W9 принята в main и её public contract проверен.
Убедиться по merged PR и содержимому свежего main; после squash старый W9 head
не обязан быть предком main. Одного закрытого статуса PR без merged недостаточно.
Если W9 не принята, можно уточнять источники/план, но реализацию W10 не начинать.
Не создавать stacked PR или ветку от feature/W9 как обход этого порядка.

После выполнения входного условия:
```powershell
git switch --no-track -c konash/week-10-participant-2-eu-routing origin/main
```
При уже существующей ветке сначала проверить base и историю. Не пересоздавать её.

Пункты методички: EU OSM graph; Rotterdam/Ruhr/Frankfurt correctness; performance smoke.
Для командного EU screen/ETL нужны принятые реализации #30/#31 либо их преемники.
До их принятия разрешены отдельные проверки своего графа и temporary integration tree;
нельзя закрыть общий DoD по своей ветке без реально доступных зависимостей.

| Группа файлов | Разрешённая работа в W10 |
|---|---|
| Новый EU OSM builder и его tests | Воспроизводимый directed graph; старый Houston output сохраняется |
| EU routing manifest/sample/expected routes | OSM provenance и topology, отдельно от Eurostat/GISCO |
| registry/road loader integration | Минимальное подключение pack через принятое решение W9 |
| routing/map validator/config/build + tests | Shortest-only EU route через прежний UI/API, без нового EU dashboard |
| benchmark/report/CI | Offline smoke и измерения полного реального коридора |
| Dockerfiles / deployment config | Только необходимая доставка routing manifests/sample и поддержка конфигурации EU; без замены default MVP |

Не переносить W9 коммиты, не копировать #30 ETL и #31 EU page, не менять
существующие DB migrations/frozen shapes. Shared boundary править с точным тестом.

## Порядок реализации

### W10.1. Согласовать identity и границы POC

- Использовать командный pack ID **`eu-nl-de-be-2024`**, без второго EU pack,
  который selector, ETL и routing воспринимают как разные наборы.
- Хранить отдельный OSM graph manifest, например
  `data/packs/eu-nl-de-be-2024/routing/manifest.yaml`, с тем же pack ID,
  собственными graph_version/network_release и OSM provenance.
  Точное расположение сверить с финальными #30/#31; freight manifests не заменять.
- `network_release_id` — identity дорожного источника, не Eurostat release и
  не GISCO zone release. Не использовать случайный или уже занятый DB FK.
- Закрепить Rotterdam endpoint, конкретную точку Ruhr (предварительно Duisburg)
  и Frankfurt am Main. Записать WGS84 координаты, выбранные OSM node IDs,
  расстояние привязки и критерии допустимости. Название Ruhr не считать одной точкой.
- Маршрут репрезентативный. Country-level NL→DE freight не доказывает перевозку
  через эти города; BE в Eurostat обозначает перевозчика, а не обязательный транзит.

### W10.2. Получить воспроизводимый EU OSM snapshot

- Приоритет — датированный согласованный OSM extract для NL и нужных частей DE
  с запасом вокруг коридора. Оценить размер до скачивания; весь Europe не нужен.
  Сохранить официальный URL, upstream timestamp, время получения, размер и SHA-256.
- Источник: [Geofabrik Europe/subregions](https://download.geofabrik.de/europe.html).
  Если используется Overpass, сохранить точный запрос, дату snapshot и исходные
  байты. Изменившийся ответ не принимать как тот же release.
- Большие PBF/raw/processed файлы оставить вне Git. Отдельно определить доступный
  immutable источник артефакта; если нет воспроизводимого доступа, не объявлять
  полный clean-clone EU acceptance закрытым.
- В репозиторий — manifests, builder, компактный нормализованный real sample
  для offline CI, контрольные маршруты и документация. Sample явно отличать от
  полного коридора; сырой OSM extract не коммитить под видом тестовых данных.
- Добавить OSM attribution и источник в документацию/UI согласно
  [официальным условиям OSM](https://www.openstreetmap.org/copyright).

### W10.2a. Доставка данных и clean-start

- Сейчас `Dockerfile.api` копирует только `data/sample`, а не `data/packs`;
  `Dockerfile.frontend` копирует из data только `sample/dev-mini`. Новый путь
  manifest сам по себе не попадёт в image. Проверить содержимое обоих images;
  точечно добавить только необходимые versioned metadata/sample либо явный
  read-only mount подготовленного graph. Не включать целиком raw/processed каталоги.
- Полный graph подготовить до старта HTTP API. Зафиксировать конкретные команды
  получения/сборки/проверки/подключения файлов из clean checkout, а не зависеть
  от локального игнорируемого файла, случайно оставшегося у автора.
- EU graph является optional deployment capability: обычный US/dev-mini Compose
  работает без него. Отсутствующий optional artifact оставляет EU planned и не
  обрушает весь startup. Если EU явно включён, неверный checksum/version/неполные
  файлы дают диагностируемую ошибку, без silent fallback на US или малый sample.
- Не публиковать малый CI sample под identity полного коридора: при одном pack ID
  использовать разные graph versions/network releases и разные тестовые registry
  конфигурации. Runtime содержит одну выбранную версию, без коллизии двух entries.
- Отдельно проверить default Compose без EU и конфигурацию с настоящим EU graph.
  Для малой CI image-проверки использовать свой fixture graph version; её успех
  не заменяет запуск Rotterdam–Frankfurt на полном extract.

### W10.3. Построить и проверить граф

- Использовать отдельный параметризованный EU builder либо аккуратно выделенный
  общий компонент; существующий Houston snapshot и его expected-route сохранить.
- Явно задавать spatial scope, фильтр highway, правила access/motor_vehicle,
  направление и версию правил построения. Не переносить лимит 350 узлов и
  RISK_BY_CLASS из Houston в EU как якобы валидные вероятности сбоев.
- Учитывать `oneway=yes/no/-1`, значения по умолчанию для поддерживаемых классов,
  roundabouts и явные overrides; проверять их отдельными fixture cases по
  [OSM oneway semantics](https://wiki.openstreetmap.org/wiki/Key:oneway).
- Не склеивать дороги по близости координат: соединение определяется общей
  топологией OSM. Сохранять подъезды/развязки и мосты; граница NL–DE не обрывает путь.
- Стабильные EdgeId выводить из однозначной направленной идентичности сегмента,
  проверять коллизии/переполнение signed-int64. Не полагаться без проверки на
  `way_id * 10000 + segment * 2` и порядок входных elements.
- Вычислять положительные конечные длины в метрах по реальной геометрии;
  порядок `[lon, lat]` и направление geometry должны соответствовать from/to.
- Повторная сборка тех же bytes/config даёт тот же graph version и содержимое;
  новая topology/policy получает новую версию. Идентичный опубликованный snapshot
  не перезаписывать; loading атомарный.
- Обычный node/edge shortest path не моделирует все turn restrictions и профиль
  грузовика. Проверить ограничения на выбранных контрольных путях по
  [OSM restriction relations](https://wiki.openstreetmap.org/wiki/Relation:restriction).
  Неподдержанный запрет на контрольном пути — незакрытый correctness gate,
  а не повод молча удалить relation. Полноценный truck-navigation профиль не заявлять.

### W10.4. Подключить граф к существующему API и frontend

- Зарегистрировать проверенный manifest через механизм W9. EU остаётся planned,
  пока реальные файлы/identity не прошли проверку; не делать ready по имени.
- Проверить existing `/data-packs`, `/roads?data_pack=...`, `/routes/compare`;
  сохранить response schemas, signed-int64 строки и same-node `geometry: null`.
- Для PostGIS использовать существующий road loader, миграции и versioned schema.
  Проверить FK, повторную загрузку, rollback и совпадение file/PostGIS geometry.
  При выборе Geofabrik не сохранять автоматически имя источника «OpenStreetMap
  via Overpass»: сейчас оно зашито в `RoadGraphPostgresStore`. Нужна минимальная
  provenance-коррекция по фактическому source с тестом, не новый ETL framework.
- Создать общий validator shortest-route request с optional risk_context;
  существующий `validateRiskRouteRequest` сохранить строгим wrapper для сценариев
  и risk UI. Не разрешать верхнеуровневый risk_lambda и некорректные endpoints.
- Для EU отправлять shortest request **без US hazard/impact/model context**.
  Safest отображать как unavailable; base-risk metric не подписывать как
  доказанную вероятность EU disruption, ноль в payload не называть «риска нет».
- Переиспользовать существующую карту/route panel и selector #28. Нужна явная
  передача выбранного pack и endpoint config в routing view, а не только показ
  дорог. После интеграции маршрут должен быть доступен из UI, не только curl.
- Выбранные pack/endpoints должны работать в production build и Docker frontend,
  не только через локальный `VITE_MAP_ROUTE_REQUEST`: сейчас Dockerfile не объявляет
  этот build arg. Предпочесть передачу валидного pack/endpoints существующему view;
  если нужен build arg, явно добавить и проверить его путь до итогового config.
- Не создавать собственные EU charts или копию international page #31.
  Самые небольшие shared navigation/build изменения согласуются с №1.
- При смене pack/версии очищать старый маршрут, отменять запросы, игнорировать
  поздние ответы; roads и route должны иметь одну graph_version.
- Проверить также hazard/freight overlays: текущая map page загружает их отдельно
  от route, поэтому смена `request.data_pack` не доказывает смену всех данных.
  Не показывать unscoped US/demo overlays рядом с EU route. Если API не умеет
  фильтровать их по pack, показать unavailable/отключить этот overlay для EU;
  не создавать вместо этого собственный EU analytics endpoint или выдуманные данные.
- Проверить в браузере сценарий selector → EU graph → маршрут → смена pack →
  Back/Forward → retry. Исполнять и проверять настоящий entrypoint. При изменении
  map lifecycle не перенести старую ошибку `pagehide`/`once:true` из map-page.js;
  BFCache сохраняет reusable page, окончательный уход освобождает ресурсы.
- Сохранить сценарный draft, reset/error/retry и BFCache регрессии W8. Если
  config shortest-only, страница сценариев показывает отсутствие risk-контекста,
  не подставляет US context и не начинает симуляцию.

### W10.5. Проверить Rotterdam–Ruhr–Frankfurt

1. Контрольные плечи: Rotterdam→Duisburg/Ruhr и Ruhr→Frankfurt; отдельно обратные
   направления — не предполагать симметрию ориентированного графа.
2. Дополнительно Rotterdam→Frankfurt как unconstrained shortest. Он не обязан
   проходить Ruhr; маршрут через Ruhr проверяется как два явно заданных плеча.
   Не добавлять waypoint REST API ради этой проверки.
3. Native path содержит существующие последовательные directed edges; начало,
   конец и сумма distance_m соответствуют snapshot. Нельзя заменять разрыв прямой линией.
4. Сопоставить Dijkstra/A* и независимый test-only oracle на небольшом подграфе.
   Для полного графа — сверка стоимости двух native алгоритмов плюс независимая
   проверка цепочки/геометрии и контрольных ограничений. Python search в production не добавлять.
5. Expected path/version не генерировать и тут же принимать тем же алгоритмом
   без независимой проверки. При равной стоимости сравнивать допустимость и длину,
   а не произвольно выбранную последовательность рёбер.
6. Проверить недостижимый endpoint, неверный ID, same-node и границы extract:
   явный статус ошибки, отсутствие stale geometry и подмены другой версией графа.
7. Записать контрольные координаты, node/edge IDs, геометрию и длину в
   воспроизводимый маршрутный отчёт; вручную просмотреть путь на существующей карте.

### W10.6. Connectors и взаимодействие с №1/№3

В прямом списке W10 №2 нет отдельного требования реализовать всю OD/ETL систему.
Однако handoff #30 ожидает graph/connectors; это явная интеграционная зависимость.

- В main `df209e0` у `core.zone_connectors` нет `policy_version`; текущий unique
  ключ — `(zone_id, network_release_id, graph_version)`. Это подтверждённый пробел
  относительно прежнего review, а не реализованная возможность. Перед сохранением
  EU connectors владельцы №1/№3 должны согласовать contract и новую миграцию,
  либо явно отказаться от persisted connectors в этой поставке. Изменять старую
  migration или скрывать policy в graph_version нельзя. Пока зависимость не решена,
  выполнять point-to-point routing и явно держать connector/assignment gate открытым.
- Country zone centroid не считать портом Rotterdam или промышленной точкой Ruhr.
  Для демонстрационных routing endpoints использовать явно задокументированную
  привязку; OD connector разрешать только при честной согласованной репрезентативной policy.
- Не присваивать country-level годовой тоннаж выбранным road edges как наблюдаемый
  факт. При assignment нужны release, period, assignment/policy version и coverage label.
- Пока этого нет, принять независимую проверку point-to-point EU graph, а командный
  freight-exposure gate оставить открытым. Не выдавать частичную командную интеграцию
  за завершённый international DoD.
- EU ML guard #30 остаётся: GDACS centroids не являются flood footprints,
  annual 2024 freight не доказывает доступность признака до July 2024 event.

### W10.7. Performance smoke

- Измерить отдельно import/graph construction и warmed native Dijkstra/A*.
  REST/pybind timing, если измеряется, вынести отдельно от чистого C++ поиска.
- Использовать Release; записать compiler/build flags, CPU/OS, SHA, graph
  version, node/edge counts, warmup/sample counts, median/p95 и expanded nodes.
- Проверять корректность каждого измеряемого ответа; first-load не включать
  в warm-route latency. Память измерять отдельно или явно писать «не измерена».
- CI: небольшой реальный нормализованный sample без network downloads,
  проверка конечности метрик и ограниченный timeout. Не требовать A* быстрее
  Dijkstra на каждом shared runner и не ставить произвольный SLA в миллисекундах.
- Полный Rotterdam–Frankfurt граф: отдельный воспроизводимый manual/targeted
  smoke с настоящими результатами. Малый CI sample не заменяет это требование.
- Результат: `docs/benchmarks/week-10-eu-router.md` и W10 delivery checklist.

## Декомпозиция коммитов и обязательные результаты

1. Provenance/graph preparation + builder validation, без регистрации неготового pack.
2. Registration + REST/native correctness tests и control routes.
3. Shortest-only frontend integration + stale-state/zero-route/risk-context tests.
4. Performance smoke + CI wiring + delivery report.

Предлагаемые **новые** файлы, имена проверить на существование:
`scripts/build_eu_osm_graph.py`,
`etl/tests/test_eu_road_graph.py`,
`backend/tests/test_week10_eu_routing.py`,
`docs/planning/week-10-participant-2.md`,
`docs/benchmarks/week-10-eu-router.md`.
Новый сценарный backend или новый route endpoint не создавать.

До builder зафиксировать поддерживаемый профиль OSM и пределы по памяти/размеру
на основании выбранного extract. Не загружать весь континент и не выдавать
искусственно нарисованный corridor за реальную OSM topology.
Если доступного источника с pinned bytes нет, точную невыполненную зависимость
описать; тестовые данные не подменяют требуемый real-data маршрут.

Приёмочная матрица:
- W10-A: реальный versioned graph, provenance и воспроизводимая подготовка.
- W10-B: оба плеча через Ruhr и отдельный direct path проверены по рёбрам/длине/геометрии.
- W10-C: same API/router/schema; EU shortest доступен, US ML для EU не запускается.
- W10-D: существующий UI позволяет получить маршрут выбранного pack без stale US data.
- W10-D2: EU graph реально доступен в выбранном deployment; default Compose
  без EU и явный запуск с EU проверены отдельно; source/sample identity не смешаны.
- W10-E: реальные Release measurements полного графа + offline correctness smoke в CI.
- W10-F: собственный diff и объединение с актуальными PR проверены; обязательные jobs зелёные.
- W10-G: connectors/assignments отдельно: либо согласованная versioned policy с
  воспроизводимым сохранением, либо явный незакрытый командный gate без выдуманных freight claims.

Выполнить общие CI checks и regression matrix R01–R14. Для R09 (policy_version)
отсутствие schema capability нельзя «исправить» отключением теста или записью policy
в произвольное поле. Решение принадлежит владельцам DB и должно быть видно в отчёте.

## Финальная передача

Отчёт должен содержать branch/head/base, PR URL (если создан), manifest/graph/source
identity, exact route nodes/edges/distances, measured performance и окружение,
test commands/results/skips, main/PR SHA compatibility, сохранённые EU ML ограничения.
Явно разделить готовность нашей части, фактическую командную интеграцию и открытые gates.
Название PR: `feat(router): complete Week 10 participant 2 EU routing POC`.
Ни один комментарий reviewer не закрывать только потому, что CI зелёный.

Короткая команда для нового агента:
> После слияния недели 9 выполни только неделю 10 участника №2 по этому файлу
> и общему плану, в konash/week-10-participant-2-eu-routing от свежего main.
> Проверь реальные EU пути, совместимость PR и все CI gates; не дублируй ETL/DB/UI коллег.
> Незакрытые интеграционные зависимости укажи явно; main не сливай.
