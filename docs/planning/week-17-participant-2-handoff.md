# W17 · участник №2: интерфейс интеграции

Основание — [общий план](week-17-unified-product-plan.md). Работа ведётся в
`konash/week-17-participant-2-unified-ui`, отдельно от `main`.
Backend dependency: PR #68, `7ffe78fc56f958d278e3cabfa0a6b1121b32d579`.
Map dependency: PR #69, `6c82b00121f1502112190c8acb393a794f0ee144`.
Обе зависимости объединены в нашей ветке с сохранением авторских коммитов.
База PR пока #68, поэтому diff включает также исходные материалы №1 из #69;
они не являются самостоятельной реализацией №2. Наши последующие integration
fixes закреплены в `23f19e9`. До включения зависимостей и shared review PR — Draft.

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

`mountAnalytics({root, store, api, showDetails, onNavigate})` возвращает `dispose()`.
Текущий тонкий adapter переиспользует существующие валидаторы MVP/EU и представляет
их внутри shell. Он не снимает `MvpContext.routing_data_pack=None` и не создаёт
альтернативный расчёт экспозиции. Модуль №1 подключается через эту точку;
существующие `features/mvp`, `international`, `road-map.js` не переписаны.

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
Совместное review модуля №1 и его будущей аналитики остаётся отдельным шагом.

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
полная карта/аналитика №1, общий clean-start/restore и окончательная A01–A28 приёмка
остаются командными условиями завершения W17. Этот handoff не закрывает их заранее.
