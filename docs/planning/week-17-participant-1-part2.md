# W17 · Участник №1 · Часть 2: общая карта и слои

24 ноября 2026. Часть 1 согласована №2 и №3 в сообщениях, переданных пользователем.
Подтверждены тестовая policy `w17-p1-test-bbox-v1` и интерфейс adapter.
Production policy и Photon-кандидат Houston 2 этим не принимаются.

## Результат

Модуль `frontend/src/features/shared-map/shared-map.js` реализует согласованный adapter.
MapLibre 6.11.2 уже закреплён в проекте; новых runtime dependencies нет.
Светлая композиция и цвета соответствуют предоставленным трём референсам:
оранжевый основной маршрут, серый пунктирный baseline, голубые угрозы,
красные перекрытия, панель слоёв справа сверху, легенда слева снизу.
Числа, адреса, минуты и геометрия из макетов не перенесены в данные.

Подложка OSM подключается напрямую, атрибуция видна и при fallback.
Ошибка отдельного тайла сохраняет уже загруженную подложку и проектные слои;
отображаются компактное сообщение и кнопка повтора. Если внешний style URL
вообще недоступен, используется нейтральный фон. Один неудачный тайл больше
не удаляет всю карту. WebGL имеет отдельное состояние ошибки.
Popup использует DOM textContent, не вставляет HTML из данных.

В опубликованном main на момент разработки общий W17 shell №2 отсутствует.
Сборка поэтому выпускает `shared-map-preview.html` для проверки того же adapter,
не заменяет index и не создаёт вторую карту внутри будущего shell.
Демо использует существующие явно учебные fixtures; Houston/EU загружают `/roads`
из явно настроенного API, без подмены Демо при ошибке. Аналитические показатели и
scenarios не реализуются этой частью. Совместное подключение к shell остаётся интеграционной задачей.

## Подключение для №2

Импортировать `createMap` из `features/shared-map/shared-map.js`,
`mountMapControls` из `map-controls.js`, CSS MapLibre и `shared-map.css`.
В собранном dist модули располагаются рядом. Передать импортированный namespace
MapLibre через `maplibre`; фабрика не загружает библиотеку из CDN.

```js
const adapter = createMap({container, config: basemapConfig, maplibre,
  onStatus: status => controls?.report(status), onSelect: selection => { /* store */ }});
const controls = mountMapControls({container: mapRegion, adapter,
  getRouteGeometry: () => currentRouteGeometry});
await adapter.ready;
const context = {pack, graphVersion, generation, analyticsIdentity};
adapter.setContext(context);
adapter.updateLayers({context, collections: {roads}});
// При уничтожении shell:
controls.dispose();
adapter.dispose();
```

`generation` — монотонный целый счётчик shell. Смена любого поля context требует
нового поколения. Новый context очищает все данные и selection; старые updates
возвращают false. Для смены вкладки без смены данных сохранять тот же context.
`analyticsIdentity` содержит identity расчёта, выпусков, assignment, периода и фильтров;
без неё аналитические коллекции отклоняются. Отмена fetch и кэш pack/version — у №2.

`installLayers()` идемпотентен; вызывается автоматически после style.load.
До ready данные и visibility сохраняются и применяются после загрузки стиля.
`clearLayers()` очищает всё; можно передать массив logical names.
`setLayerVisibility(name, boolean)` сохраняет данные и синхронизируется с легендой
через подписку `subscribe(listener)`. Controls автоматически скрывают пустые
слои и отражают программные изменения visibility; unsubscribe возвращается подпиской. `fitRoute(null)` ничего не рисует; zero/unreachable
передаются пустой коллекцией. `resize()` доступен явно, также используется ResizeObserver.
`retryBasemap()` повторяет загрузку только подложки. `dispose()` идемпотентен.

## Handoff names v1

| Logical collection | Source | Слои по порядку |
|---|---|---|
| coverage | fdr-coverage | fdr-coverage-fill, fdr-coverage-line |
| analytics | fdr-analytics | fdr-analytics-fill, fdr-analytics-line |
| roads | fdr-roads | fdr-roads-line |
| hazards | fdr-hazards | fdr-hazards-fill, fdr-hazards-line, fdr-hazards-point |
| closures | fdr-closures | fdr-closures-line |
| baseline | fdr-baseline | fdr-baseline-line |
| route | fdr-route | fdr-route-line |
| endpoints | fdr-endpoints | fdr-endpoints-point |
| selection | fdr-selection | fdr-selection-fill, fdr-selection-line, fdr-selection-point |

Это отдельное пространство имён; существующие road-map/hazard-map IDs не переименованы.
Коллекции — GeoJSON WGS84 [longitude, latitude]. IDs остаются строками.
Для roads используется существующий validateRoads. route/baseline требуют
`graph_version`, совпадающий с context; готовый response можно преобразовать
существующим routeCollection и разделить на текущий и альтернативный варианты.
Для closures передавать только фактически выбранные/подтверждённые геометрии.
Для hazards передавать provenance в properties; отсутствие сведений не заменяется
выдуманным источником или временем обновления.

coverage.json содержит три source bbox из доказательств части 1. Они не являются
полигоном дорожного покрытия и не гарантируют маршрут. Карта не обрезает граф,
маршрут или ближайшие узлы по bbox. Проверка пользовательских координат — backend.
Перед интеграцией №2 закрепляет перечисленные names в consumer; дальнейшие
переименования согласуются вместе с потребителем.

## Настройки сборки

- `VITE_MAP_BASEMAP_ENABLED=false`: отключить подложку явно.
- `VITE_MAP_STYLE_URL`: внешний style URL.
- `VITE_MAP_TILE_URL`: raster template, если не выбран style URL.
- `VITE_MAP_ATTRIBUTION`: обязательна при custom style/tiles; только доверенная настройка.
- `VITE_API_URL`: API для страницы проверки; по умолчанию `/api/v1`.

Сборка выпускает `shared-map-config.json` и копирует модули/CSS/coverage.
Shell должен передать этот basemap config в createMap. Эти настройки не меняют
исторические самостоятельные страницы, которые ещё не переведены на adapter.

## Проверки и границы результата

На актуальных frontend исходниках main `63d666e` с изменениями этой части:
**179 tests passed**, lint/typecheck/build успешно, Node 24.22.3.
Для существующих build-tests использован `VITE_API_URL=http://127.0.0.1:8000/api/v1`:
их fetch stub требует абсолютный URL. Отдельная сборка с `/api/v1` также прошла.
Новые JS-модули дополнительно проверены через node --check.

Поведенческие тесты `frontend/tests/shared-map.test.mjs` проверяют
порядок/идемпотентность слоёв, отложенные updates, stale/cross-pack/analytics guards,
целостность IDs, атомарный отказ некорректных данных, fallback/retry с сохранением
visibility, нулевой маршрут и dispose. Браузерная проверка использует настоящий
MapLibre canvas и намеренно недоступные тайлы; проверены controls, retry,
ширины 1280/768/375 и отсутствие page exceptions.

Публичные OSM tiles дополнительно проверены живым Chromium: HTTP 200, реальная
подложка видна. Полный EU render/performance и совместная UI/map-приёмка остаются
задачами интеграции и приёмки.

Воспроизведение браузерной проверки после обычной сборки:

```sh
python3 -m http.server 8765 --bind 127.0.0.1 --directory frontend/dist
# В другом терминале, Playwright установлен отдельно:
node frontend/scripts/check-shared-map-browser.cjs
```

Скрипт принимает `PLAYWRIGHT_MODULE`, `CHROMIUM_EXECUTABLE`, `MAP_PREVIEW_URL`
и `MAP_SCREENSHOT_DIR`. Он намеренно блокирует OSM tiles и не является проверкой
доступности внешнего сервиса. Проверяет также открытие popup и постоянную атрибуцию.

## Доработка после визуальной проверки

Светлая компактная шапка и выбор территории, карточки учебных маршрутов с
фактическими расстояниями fixture, уменьшенные панели, popup, постоянная атрибуция.
Техническое описание перенесено в «О данных». Пустые слои скрыты; legend и controls
подписаны на один state adapter. На ширинах 1280/768/375 горизонтального overflow нет.
Демо сохраняет честную синтетическую геометрию; реальные улицы не выдумываются.

Первоначальная сетевая ошибка ERR_CONNECTION_RESET воспроизводилась для OSM.
После восстановления соединения выполнена live-проверка: OSM tiles HTTP 200,
PNG, улицы отображаются. Отдельный запрос CARTO также вернул HTTP 200, но приложение
использует OSM. Восемь новых unit tests дополнены браузерной проверкой переключения
маршрутов, popup, атрибуции и очистки при смене территории/HTTP 503.

Часть 2 завершена как подключаемый модуль карты и проверяемая страница.
Интеграция в единый shell №2 и общая приёмка остаются в частях 4–5.
