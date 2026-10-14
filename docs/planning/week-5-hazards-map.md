# W5: HazardLayer и карточка события

Продолжение существующей W4 MapLibre-страницы и JS-сборки. Framework и REST модели
не менялись. Код: `frontend/src/features/hazards/hazard-map.js`; wiring — map-page.js.

## Локальный запуск

Node 24, из frontend:

```sh
npm ci
npm test
npm run build
python3 -m http.server 8765 --bind 127.0.0.1 --directory dist
```

Открыть `http://127.0.0.1:8765/map.html`. Windows: `py` вместо `python3`.
Preview работает без внешних API, токенов и тайлов.

## Поведение и данные

Карта показывает roads, shortest route, freight zones и hazards с переключателями.
Freight zones берутся из dev-mini/freight_zones.geojson; суммарный outbound tonnage
считается из W3 freight-flows-preview.json. Это области O-D, не назначенные дороге
потоки и не оценка affected tonnage. На текущем fixture 2 зоны, 150 000 т.
Fit to data учитывает все загруженные геометрии, включая polygon/point hazards.

Preview использует отдельные contracts/examples/hazards-preview.json и hazard-detail-preview.json. Общие API-примеры из main сохранены.
Polygon/MultiPolygon рисуются площадью, LineString линией, Point экранным маркером
без выдуманного географического буфера. Synthetic источник и fixture method видны
в карточке; подпись preview сохраняется. Confidence не выдается за risk probability.

Событие выбирается кликом на геометрии или клавиатурой через select. Карточка
показывает source/method/confidence, severity и UTC start/end. NULL end/severity
отображается как Unknown. Перезагрузка очищает выбор и старые данные. Старый
ответ после нового выбора/reload/unmount не может восстановить прежнюю карточку.
Ошибку детали можно повторить кнопкой Reload selected event; ошибку списка — Reload data.
Road/route и hazard/freight статусы независимы. Внешние строки выводятся через textContent.

## Подключение API с №3

Сохраняются W4 переменные VITE_MAP_MODE=api, VITE_MAP_ROADS_URL,
VITE_MAP_ROUTE_URL и VITE_MAP_ROUTE_REQUEST. Дополнительно:

```text
VITE_MAP_HAZARDS_URL=<API base>/hazards?<утверждённые bbox/time/type/pack параметры>
VITE_MAP_HAZARD_DETAIL_URL=<API base>/hazards/{id}
```

`{id}` заменяется на URL-encoded ID. Это публичная build-конфигурация, без секретов.
Loader сохраняет query string; при ошибке нет автоматической подстановки fixture.
По умолчанию API URL строятся из VITE_API_URL: /hazards и /hazards/{id}. Явные VITE_MAP_* переопределяют эти адреса. Параметры bbox/time/type
нужно согласовать с backend №3: их наличие в URL не доказывает, что endpoint их применяет.
Автообновление по движению viewport и UI фильтров пока не реализованы.

Текущий контракт из backend/app/schemas.py:

- list: массив `{id,type,severity,start_at,end_at,geometry}`;
- detail: `{id,type,severity,start_at,end_at,source,geometry_method,confidence}`;
- `id` — string; geometry — GeoJSON Point/LineString/Polygon/MultiPolygon;
- timestamps с timezone; end_at nullable. Frontend также умеет показывать nullable
  severity из DB draft, и list/detail REST-модели допускают явный null для неизвестной severity.

Один list item сейчас содержит одну geometry; detail описывает её метод/confidence.
Для нескольких геометрий одного события DB draft требует согласованного расширения
OpenAPI (например, массив геометрий с отдельными metadata). UI не выбирает часть
события случайно и не выдает reference hazard_features за действующий API.
В API-режиме freight overlay сообщает об отсутствии spatial freight endpoint;
preview-зоны в live mode не подмешиваются. Для полного live W5 DoD нужен endpoint №3.

## Проверки

`frontend/tests/hazard-map.test.mjs`: согласованность fixtures, геометрия/координаты,
nullable значения, XSS-safe текст карточки, late responses, errors/empty/retry,
freight totals, marker semantics, API URL encoding и отсутствие fallback.
Прежние W4-тесты сохраняются. Фактические результаты — week-5-checklist.md.
