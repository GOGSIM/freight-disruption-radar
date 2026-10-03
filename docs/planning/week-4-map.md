# W4: карта дорог и маршрута

Страница `frontend/src/features/map/map.html` встроена в существующую JS-сборку.
Ссылка «Open road network & route map» добавлена на dashboard. Перевод всего
frontend на React/Vite остаётся отдельной командной задачей.

## Запуск

Node 24, из `frontend`:

```sh
npm ci
npm run build
python3 -m http.server 8764 --bind 127.0.0.1 --directory dist
```

Открыть `http://127.0.0.1:8764/map.html`. На Windows вместо `python3` можно использовать `py`.
`npm run dev` в исходном проекте пока placeholder; для этой сборки используется
статический сервер выше.

MapLibre 6.11.2 и его worker/CSS копируются из npm-пакета в dist; страница
не использует CDN, ключи, внешние тайлы или live API в preview. Подложка однотонная,
это карта геометрии графа, а не уличная картографическая подложка.

## Что сделано

- Road GeoJSON layer и shortest route layer поверх дорог, отдельные переключатели.
- Fit to data, pan/zoom, шкала метров, адаптивная компоновка.
- Loading, empty, error, retry; старый маршрут очищается до запроса.
- При ошибке route остаются уже загруженные дороги. Запоздалый ответ предыдущего
  reload не меняет карту. Несовместимая graph_version вызывает ошибку.
- Без safest в W4 ответ остаётся допустимым. `shortest: null` отображается без линии;
  same-node `distance_m: 0, edge_ids: [], geometry: null` также без выдуманной линии.
- Проверяются типы, диапазоны координат, повторные edge IDs и геометрия.

## Данные preview

`contracts/examples/roads-preview.json` — versioned synthetic fixture из CSV
dev-mini, 12 направленных рёбер. Тест проверяет каждый edge ID и его координаты
по исходным CSV. Маршрут использует существующий `route-comparison.json`.
Длины берутся из routing response, а не измеряются по нарисованным линиям.
Fixture distances условные, не геодезические. В интерфейсе явно написано,
что это synthetic preview, не реальный OSM маршрут.

## Подключение API с №3

Сборка по умолчанию: `VITE_MAP_MODE=preview`.
Для API задать перед `npm run build`:

```text
VITE_MAP_MODE=api
VITE_MAP_ROADS_URL=<утверждённый URL дорог выбранного графа>
VITE_MAP_ROUTE_URL=<API base>/routes/compare
VITE_MAP_ROUTE_REQUEST=<JSON запроса по текущему OpenAPI>
```

Это публичная build-конфигурация: не помещать сюда токены. Roads загружаются GET,
route — POST с JSON. Mock fallback в API-режиме отсутствует. Сервер должен
разрешать CORS для frontend, если origins различаются. Сейчас roads endpoint
в backend отсутствует; существующий routes/compare может возвращать fixture.
API-режим сам по себе не доказывает реальное OSM routing.

Проект road response для согласования (не объявленный REST endpoint):

```json
{
  "type": "FeatureCollection",
  "graph_version": "dev-mini-v1",
  "features": [{
    "type": "Feature",
    "properties": {"edge_id": "101"},
    "geometry": {"type": "LineString", "coordinates": [[-95.4,29.75],[-95.38,29.75]]}
  }]
}
```

Edge IDs — десятичные строки для сохранения bigint без потери точности в JS.
Graph version должен однозначно обозначать snapshot выбранного pack; оба URL
и POST body должны ссылаться на него. Python/Pydantic → OpenAPI остаётся
источником REST-контракта после реализации endpoint. Варианты empty/same-node
также требуют согласования с №3, текущий Pydantic не расширяется этой UI-задачей.

SQL `database/queries/road_features.sql` возвращает эту GeoJSON-структуру для
пары release/version, сохраняя направление геометрии и string edge IDs.
Это reference full-snapshot query; перед API на большом регионе нужны bbox,
лимит и явный контракт неполной выдачи. Производительность не измерялась.

MapLibre API: [Map](https://maplibre.org/maplibre-gl-js/docs/API/classes/Map/),
[GeoJSONSource](https://maplibre.org/maplibre-gl-js/docs/API/classes/GeoJSONSource/).
