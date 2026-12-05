# W17 · участник №2: интерфейс интеграции

Основание — [общий план](week-17-unified-product-plan.md). #68/#69/#71 уже
объединены в main. Исправления общей проверки ведутся в Draft #73,
`codex/w17-shared-audit-fixes`, отдельно от main.
Актуальные UI-2/PERF-2/REG-2 — [исправления и проверки 5 декабря](../review/w17-participant-2-2026-12-05.md),
runtime `da0a800a379ba9c2dd54d36912d83ea74b944816`.
Предыдущее [восстановление после неуспешного возврата](week-17-pending-recovery-2026-12-04.md) сохраняет свой SHA.
Предыдущая [интеграция расширенного W17 scope](week-17-integration-2026-12-03.md) сохраняет свой SHA.
Предыдущее [исправление черновика](week-17-draft-retry-2026-12-02.md) сохраняет свой SHA.
Предыдущее [ревью 2 декабря](week-17-review-2026-12-02.md) сохраняет свой SHA.
Backend dependency: PR #68, `d8d49b3fd5187be28162fc6de8519353dfb1725a`.
Map/analytics dependency: PR #69, `891f771c6e230de87cc617710a44a17f6260705b`.
Обе зависимости были объединены в нашей ветке с сохранением авторских коммитов.
В историческом stacked PR71 база была #68, а diff включал материалы №1 из #69;
они не являлись самостоятельной реализацией №2. Наши integration
fixes первоначально закреплены в `23f19e9`; обновления зависимостей —
`f67c31c`, `f37ab80`, `ab38f72`, `a4ac1b6`, `dd92788`, `2fa6e23`, `1507f89`, `2bccb53` и `7bdc944`;
последние review fixes — `01caec4` (ранее `28bb451`).
PR71 завершён. Окончательная совместная приёмка текущего Draft73 остаётся
отдельной: после UI runtime нужен capture №3 и независимое frontend review №1.

## Согласование с №3

- Search / resolve / capabilities используются по `docs/api/geocoding.md` из #68.
- API base по умолчанию `/api/v1`; явный HTTP(S) dev override проходит общий
  normalizer #68. Неверная конфигурация не переключает клиент на cloud demo.
- Node/edge IDs остаются каноническими signed-int64 строками. Network release в
  capabilities/resolve/headers — строка; существующий Scenario DTO сохраняет integer.
- Resolve получает обе исходные координаты и ожидаемые graph/network/policy.
  После него route POST также получает **исходные** координаты. Набор EU arrival
  states не сводится к первому ID.
- `If-Routing-Graph-Version`, `If-Routing-Network-Release`,
  `If-Endpoint-Policy-Version` отправляются согласно типу запроса. Объект `Headers`
  копируется через `new Headers`, сохраняя Content-Type и Accept.
- Основной UI использует существующий `compare-diagnostics` и Scenario core:
  native traces, ручной ноль, baseline и provenance сохраняются. Старый формат
  `routes/compare` и сохранённые результаты обоих форматов поддерживаются.
- Восстановление scenario/result URL — GET-only. Новая baseline / новый result
  требуют кнопки. История читается при недоступности native/model; для проверки
  полной трассировки по рёбрам нужен загруженный соответствующий снимок дорог.
- `unknown` capability не объявляется `ready`: разрешён явный запрос, а его
  результат определяет доступность. Unsupported/unavailable функции объясняются.
- Адрес ищется по Enter/кнопке; кандидат выбирается явно. Изменение текста/pack
  снимает выбор, swap очищает результат и требует нового направленного расчёта.

Параметры `w17-p1-test-bbox-v1` согласованы для изолированной проверки:
Houston 500 м / EU 1000 м, включительный bbox **исходной** координаты,
`distance <= limit` до округления. Snapped endpoint может быть снаружи;
граф и путь не обрезаются. Это не production policy и не включение default policy.

## Подключение карты и аналитики №1

Единственная точка запуска — `frontend/src/app/unified/entry.js`. `app.js` не
выполняет mount при импорте. Подключение согласованного модуля:

```js
mountUnified(document, {createMap, mountAnalytics});
```

Shell ожидает async `createMap({container, config, onStatus, onPoint, onEdge})`.
Результат — adapter с `ready: Promise` и операциями:

| Операция | Условие |
|---|---|
| `setContext({pack, graphVersion, generation, analyticsIdentity})` | pack — строковый ID; generation меняется при несовместимом вводе/pack; graphVersion может отсутствовать до capabilities |
| `installLayers()` | Идемпотентная установка после загрузки/смены стиля |
| `updateLayers({context, collections})` | Проверка pack/version/generation; аналитика дополнительно проверяет analyticsIdentity |
| `clearLayers()`, `setLayerVisibility(name, visible)` | Без нового canvas и удаления сохранённых результатов |
| `fitRoute(geometry, {padding})`, `resize()` | null geometry не превращается в выдуманную линию |
| `dispose()` | Вызывает только shell при окончательном закрытии |

Дополнительные необязательные операции текущего adapter: `fitCoverage(bbox)`,
`retryBasemap()`. Физические MapLibre IDs остаются внутренними для adapter.
Внешние logical collection names:

`coverage`, `roads`, `baseline`, `route`, `edits`, `endpoints`, `connections`,
`selection`, `freight`, `zones`, `hazards`, `affected`, `load`.

GeoJSON использует `[lon, lat]`; ID свойств — строки. Callback `onPoint({lat,lon})`
возвращает true, если клик использован для endpoint/polygon; в таком случае
`onEdge` и popup того же клика не должны срабатывать. `onEdge(id)` получает строку.
`onStatus` shell использует `{status, message}`: loading / ready / warning / error.
`mountMapControls.report` из нового модуля №1 использует `{state, message}` —
при подключении нужно явно сопоставить статусы (например tiles-error → warning),
не создавать второй layer control поверх shell.

`analyticsIdentity` канонически включает run, freight release, assignment,
период и фильтры либо закреплённые EU releases/period. Одной graph version
для аналитических слоёв недостаточно. Смена/сброс identity очищает старые слои/KPI.

`mountAnalytics({root, store, api, fetcher, onNavigate})` возвращает `dispose()`.
В основном shell подключён `unified-analytics/analytics-shell-slot.js` участника №1
с тем же fetcher и общим lifecycle. Он переиспользует валидаторы MVP/EU и сохраняет
`MvpContext.routing_data_pack=None`. Слои analytics/loads переводятся в
freight/zones/load; карта, легенда и controls используют общий graph+network gate.
Сводка и подробная таблица получают один фильтр товара. KPI используют формат
metric(value, label, unit), неизвестные значения остаются NULL, а не нулём.

`map-host.js` теперь является тонкой границей над `features/shared-map/shared-map.js`
из #69; отдельный fallback Map удалён. Shell сохраняет свои controls, поэтому
`mountMapControls` дополнительно не монтируется и второй панели/карты нет.
`onPoint` добавлен перед обработкой selection/popup; `onSelect.features` позволяет
выбрать directed road под наложенным route. Исходные IDs не преобразуются в Number.

Коллекция shell `edits` делится на `closures` (blocked) и `edits` (manual risk),
обе управляются одним переключателем. Добавлены logical freight/zones/affected/
load/connections; существующие names из #69 сохранены. Ручные изменения видны
только в режиме сценария. В режиме маршрута geometry соответствует baseline
cards; переключение view само по себе не меняет camera.

Bridge преобразует поколение shell в монотонное поколение renderer. До получения
graphVersion данные не отправляются фабрике. При том же pack/graph дороги и bbox
сохраняются; аналитические коллекции сохраняются только при прежней identity.
Неизменённые immutable GeoJSON не валидируются/клонируются повторно на каждом
input или переключении вкладки. Смена территории очищает источники и markers.

Basemap config берётся из `shared-map-config.json`: применяются VITE_MAP_* настройки
из #69, а не параллельный набор настроек. WebGL wrapper event обрабатывается
через originalEvent. Для QA доступны dataset.layersState и метрики дорог;
`?measure=1` включает локальный PerformanceObserver long tasks без отправки данных.
API валидирует и индексирует большой immutable snapshot порциями с отменой и
yield; shared map использует проверенный массив features и пакетный Blob, сохраняя
все directed IDs и геометрию. Проверенные feature/properties/geometry и вложенные
координаты фиксируются от изменения перед проверкой каждой порции; envelope и
массив features — до первого yield. Proof публикуется только после полного успеха.
Source-ready выставляется после загрузки настоящего
источника дорог, а не его временной пустой коллекции. Прогресс подготовки графа
не заменяет предупреждения подложки. Совместная визуальная приёмка остаётся открытой.

Полный EU передаётся частями по 8192 features: 20 источников для 162787 рёбер.
Готовность требует загрузки всех частей; переключатель подложки не затрагивает
дорожные части, смена стиля восстанавливает их, очистка снимает все части.
`?measure=1` отдельно показывает время получения headers, чтения/декодирования/
разбора body, validation/freeze и index. Последние два времени включают yield,
а body time включает передачу тела: это не отдельный замер чистого JSON.parse.
Метрики доступны только локально в DOM; телеметрия не отправляется.

## Переходы с локальным черновиком

Черновики живут только до закрытия страницы: максимум три identity
`pack + graph_version + network_release_id`, до 64 КиБ UTF-8 на каждую.
Сохраняются поля точек, явно выбранный адрес, параметры риска, имя и overrides.
GeoJSON дорог, геометрия маршрута, диагностические envelopes и выдача поиска
не попадают в черновик, `history.state` или session storage.

| Переход | Поведение |
|---|---|
| Другая территория, другой URL-контекст, загрузка сохранённого сценария или reload при несохранённых изменениях | Явное подтверждение; отмена сохраняет состояние и действующие async-запросы |
| Отмена Back/Forward | Возврат через history.go(delta), если позиция известна Navigation API либо индексы принадлежат одному подтверждённому сегменту; иначе явный безопасный отказ без угаданного go. Соседние записи не перезаписываются, GET/POST и сброса сценария нет |
| Другая вкладка того же URL-контекста | Baseline и overrides сохраняются; смена аналитической выборки очищает её прежние данные |
| Возврат в прежнюю identity | Восстанавливаются только небольшие поля черновика; новый baseline запускается кнопкой «Построить» |
| Изменились pack, graph или network release | Прежний черновик не применяется к новой identity |
| Ошибка нового baseline | Черновик остаётся доступен для явного повторного расчёта; scenario POST не выполняется |
| Очистка одной точки | Режим ввода и другая точка сохраняются, старый поиск отменяется, прежний маршрут очищается |
| Уход с вкладки маршрута, в том числе через историю | Выбор точки на карте отменяется; клик на другой вкладке не меняет A/Б и рассчитанный baseline |
| Подтверждённая ручная перепроверка территории | Кеш дорог выбранного pack сбрасывается, выполняются новые capabilities и GET roads. При отказе старые дороги не показываются; поздний старый ответ не возвращает их в кеш |
| Повтор после ошибки roads/capabilities | Небольшие редактируемые поля остаются живым локальным черновиком: имя, overrides, A/Б и pinned risk context. Новый baseline требует кнопки; старый кеш не заменяет свежие правки пользователя |
| Уход и неуспешный возврат в прежнюю территорию, затем повтор | Пустое состояние до загрузки дорог не заменяет сохранённый черновик. Восстановление ждёт свежие capabilities/roads с прежней identity; новый ввод, явная очистка и выбранный URL/saved-контекст имеют приоритет |
| Завершение полигона | Видимые loading/error состояния; отмена/reset/смена контекста не позволяют позднему ответу восстановить edits |

После явного успешного baseline overrides восстанавливаются локально;
публикация сценария остаётся отдельным действием. Ввод, изменённый во время
загрузки дорог, не заменяется запоздалым восстановлением черновика.

History adapter хранит только индекс/идентификатор сессии, сохраняя чужие поля
history.state. Отложенный явный переход остаётся push после нормализации URL.
Принятая чужая запись остаётся без нашего индекса: порядок не выводится из того,
что запись была посещена позднее. Явный push из неё начинает новый сегмент.
В старом браузере без Navigation API откат между неизвестными или разными
сегментами не угадывается: интерфейс сообщает об ограничении, не перезаписывает
историю и сохраняет черновик на экране. Ручной возврат остаётся доступен.
«Учебные узлы» имеют отдельное обозначение только для точного Demo graph;
переключатель дорог согласованно скрывает линии, узлы и их легенду.

Ограничения поиска используют структурированные `reason_code` и `Retry-After`,
включая `provider_rate_limited` и `local_rate_limited`; повтор запускает пользователь.
Ошибки polygon selection «более 500 переходов» и «нет переходов» показываются
отдельно. Они не добавляют частичные overrides, не запускают scenario POST
и не убирают baseline; доступны отмена и повтор меньшей областью.

## Проверки и приёмка

Из `frontend` на Node 24:

```powershell
node scripts/check-unified.mjs
node --run lint
node --run typecheck
node --test tests/*.test.mjs
node scripts/build.mjs
```

Npm также запускает новые prelint/pretypecheck. Dependency lock не изменён.
Настоящий HTTP/native прогон frontend-клиента пишет только тестовые сценарии:

```powershell
node scripts/rehearse-unified.mjs --origin http://localhost:18086 --cases ../build/week17/resolve-cases.json
```

`--cases` берётся из материалов №1; origin должен принадлежать отдельному loopback
стеку. Проверяются четыре source-coordinate пары, reverse, zero, три отрицательные
пробы, блокировки и GET-only история. Публичный геокодер этот прогон не вызывает.
Исходные offline expectations не переносятся автоматически на Photon candidates.

Существующие browser workflow entrypoints обновлены для единого shell, сохраняя
реальные HTTP/DB/native/ML проверки и заменяя лишь устаревшие selectors/auto-reload
ожидания. В автоматических browser tests только OSM tiles заменяются локальным PNG.
Живые OSM/Photon проверяются отдельно; fixtures не объявляются live evidence.

W16 inventories/измерения не изменены. Новый совместный baseline, итоговый CI run,
общий clean-start/restore и окончательная A01–A28 приёмка
остаются командными условиями завершения W17. Этот handoff не закрывает их заранее.

Исполняемый W17 integrity gate и исходные полные candidate records подготовлены №3
в #68 и подключены в нашей ветке. Router/UI policy проверена №2: она включает
frontend/C++, общие backend/policy/proxy/restore/checker/workflow inputs.
Под прежним scope после UI исправлений добавлялся цельный router record `p2-review-20261202`
из committed source `8dd2eb283609573293bbfffbc493e354d985df86`; три прежних records
тогда сохранялись без изменений, backend выбирал исходный `joint` record.
В том историческом состоянии обе команды CI проходили, а
`--require-integrated` отклонял все три pending PR.
Это проверка состава и байтов кандидата, а не общее разрешение merge/release.

Последующее исправление repeated reload хранит живые editable поля при отказе,
сохраняя отдельный желаемый выбор ML и строгую identity при восстановлении.
Его исторический router record — `p2-draft-retry-20261202`, source `28bb451`;
четыре предыдущих records и backend `joint` тогда сохранялись без изменений.

03.12 подключён новый scope с `.dockerignore` из #68 и карта #69 с приоритетом
перекрытий над маршрутами. Актуальные два inventories взяты целиком из #68:
по три records, выбран `joint` (598 router /435 backend files), pending=3.
Наши UI/draft/history исходники побайтово сохранены. Старые UI records с прежним
scope остались только историческими в Git; в новые JSON они не переносились.

04.12 после исправления неуспешного возврата добавлен полный router candidate
`p2-pending-recovery-20261204` из source `01caec4b758f6f77f0dd07328881eadcf60bf576`.
Он использует текущий расширенный scope из598 файлов; от его `joint` отличаются
только controller и unified tests. Три исходных records сохранены целиком,
backend inventory не изменён (по-прежнему `joint`,435 файлов), pending=3.
Проверены126 targeted и332×2 frontend tests, lint/typecheck/build и браузерный
сценарий отказа Demo capabilities503 →Houston →Demo503 →повтор200. До явного
«Построить» новых POST нет. Подробности и ограничения — в актуальном отчёте.

05.12 добавлены capabilities-aware Demo-пример, отдельный EU response worker
с порциями1024 features и адаптивная индексация. Валидация/freeze/index остаются
до публикации, а main thread не читает весь EU JSON одной задачей. Проверены
348×2 frontend tests, current browser UX и обе policy-конфигурации. Backend
snapshot437 совпадает; router требует capture604 файлов после8 новых/изменённых
UI inputs. Прежние dated inventories выше остаются evidence своих источников.
