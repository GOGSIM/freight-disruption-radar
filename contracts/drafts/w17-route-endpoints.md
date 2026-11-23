# w17-route-endpoints — DRAFT

Не действующий API; согласование №1/№2 ожидается. [Общие правила и индекс](README.md).

### 6.4 `POST /api/v1/route-endpoints/resolve`

Request: `POST /api/v1/route-endpoints/resolve`, `Content-Type: application/json`.

```json
{
  "data_pack": "eu-nl-de-be-2024",
  "graph_version": "eu-osm-corridor-20261108-56f41ba47f7c-v2",
  "network_release_id": "2026110803",
  "endpoint_policy_version": "w17-eu-draft-1",
  "origin": {"lat":51.94,"lon":4.435},
  "destination": {"lat":51.4546,"lon":6.7803}
}
```

| Request поле | Тип / обязательность / ограничения | Назначение |
|---|---|---|
| `data_pack` | string, обяз., known pack, max100 | Территория, никакого default dev-mini при ошибке |
| `graph_version` | string, обяз., nonblank≤200 | Ожидаемая версия; stale →409 |
| `network_release_id` | positive signed-int64 string, обяз. | Отличить переимпорт/иной release при совпавшем имени graph |
| `endpoint_policy_version` | nonblank string≤200, обяз. | Не принять старый max distance после смены политики; mismatch →409 |
| `origin`, `destination` | Coordinate, обяз. | Координаты адреса/клика/ручного ввода. В этот draft node IDs и address strings не входят; старый route ID API остаётся |

**200 response fixture** на controls Rotterdam→Duisburg, при условно активированной draft policy 1000 m в тестовой конфигурации:

```json
{
  "data_pack": "eu-nl-de-be-2024",
  "graph_version": "eu-osm-corridor-20261108-56f41ba47f7c-v2",
  "network_release_id": "2026110803",
  "endpoint_policy_version": "w17-eu-draft-1",
  "valid": true,
  "origin": {
    "valid": true,
    "input": {"lat":51.94,"lon":4.435},
    "snapped": {"lat":51.93924,"lon":4.4293618},
    "snap_distance_m": 395.6336704849355,
    "max_snap_distance_m": 1000.0,
    "physical_node_id": "10020927641",
    "node_ids": ["712655440475846078"],
    "mode": "neutral-origin",
    "reason": null
  },
  "destination": {
    "valid": true,
    "input": {"lat":51.4546,"lon":6.7803},
    "snapped": {"lat":51.4501297,"lon":6.7787643},
    "snap_distance_m": 508.33743996364376,
    "max_snap_distance_m": 1000.0,
    "physical_node_id": "79526894",
    "node_ids": ["5583644712853929487","7904885825345580306"],
    "mode": "arrival-state-set",
    "reason": null
  }
}
```

Для US `mode="node"`, `node_ids` содержит ровно один ID, `physical_node_id` равен ему. Для EU origin всегда один neutral start; destination — весь сохранённый target set физического endpoint. `node_ids` сортировать по signed integer, не lexicographically. Не сокращать до первого ID и не выбирать incoming approach от имени пользователя.

| Response поле | Тип / обязательность / ограничения | Назначение |
|---|---|---|
| Identity fields | Как request, обяз. | Фактическая server identity, equality с request до разрешения |
| `valid` | bool, обяз.; AND двух endpoints | Resolve не обещает достижимость пути |
| `origin`,`destination` | EndpointResult, обяз. | Отдельные результаты A/Б |
| `EndpointResult.valid` | bool, обяз. | Можно передать точку в routing validation |
| `input`,`snapped` | Coordinate / Coordinate либо null, обяз. | Не путать пользовательскую и сетевую точку |
| `snap_distance_m` | finite number≥0 либо null, обяз. | Null если не искали endpoint; метры Haversine |
| `max_snap_distance_m` | finite positive number, обяз. | Server policy для UI; сравнение до округления |
| `physical_node_id` | signed-int64 string либо null, обяз. | Provenance физической точки, не замена node IDs |
| `node_ids` | array canonical signed-int64 strings, обяз.; unique, ≥1 для valid; пусто для invalid | Допустимые search states. Для rejected endpoint не отдавать usable targets |
| `mode` | enum `node`,`neutral-origin`,`arrival-state-set`, обяз. | Семантика endpoint по pack/стороне |
| `reason` | Reason либо null, обяз. | Null только при valid, иначе код и короткая причина |

Алгоритм policy: known pack → expected graph/network/policy identity → finite coordinates → agreed coverage check → nearest по прежнему Haversine/tie rule → distance threshold → endpoint results. Ровно threshold допустим, threshold+ε нет; расчёт в полной точности, округление только UI. Для EU neutral start и targets берутся из **одной** физической группы. Нельзя расширять snap radius или подбирать другой компонент, чтобы принудительно найти путь.

Выбор HTTP semantics: draft **422** при отказе любого endpoint; `details.resolution` содержит оба результата и `valid=false`, чтобы UI показал A/Б и пригодную другую сторону. Это бизнес-validation, отличается от schema 422. Альтернатива 200 valid=false возможна только после явного изменения draft с №2; не поддерживать одновременно две формы.

**422 outside coverage:** request с теми же identity и origin `{lat:0,lon:0}`; destination — Duisburg из success:

```json
{
  "error": {
    "code": "invalid_request",
    "message": "Origin is outside the supported territory",
    "details": {
      "reason_code": "endpoint_rejected",
      "resolution": {
        "data_pack": "eu-nl-de-be-2024",
        "graph_version": "eu-osm-corridor-20261108-56f41ba47f7c-v2",
        "network_release_id": "2026110803",
        "endpoint_policy_version": "w17-eu-draft-1",
        "valid": false,
        "origin": {"valid":false,"input":{"lat":0,"lon":0},"snapped":null,"snap_distance_m":null,"max_snap_distance_m":1000.0,"physical_node_id":null,"node_ids":[],"mode":"neutral-origin","reason":{"code":"outside_coverage","message":"Точка A вне территории"}},
        "destination": {"valid":true,"input":{"lat":51.4546,"lon":6.7803},"snapped":{"lat":51.4501297,"lon":6.7787643},"snap_distance_m":508.33743996364376,"max_snap_distance_m":1000.0,"physical_node_id":"79526894","node_ids":["5583644712853929487","7904885825345580306"],"mode":"arrival-state-set","reason":null}
      }
    },
    "request_id": "w17-resolve-422"
  }
}
```

Второй fixture отказа: coordinate внутри bbox, nearest distance > threshold → тот же envelope/resolution, rejected endpoint `reason.code="snap_distance_exceeded"`, `snapped` и фактическая `snap_distance_m` могут быть диагностическими, но `node_ids=[]` и valid=false. Конкретную real in-bbox far coordinate вычислить из snapshot с №1; до этого использовать маленький generated graph fixture, не выдавать выдуманный distance за измерение Houston.

**409 stale:** request из success с `graph_version="old-version"`:

```json
{"error":{"code":"context_conflict","message":"Graph identity changed; reload capabilities","details":{"reason_code":"graph_identity_mismatch","data_pack":"eu-nl-de-be-2024","expected":{"graph_version":"old-version","network_release_id":"2026110803"},"actual":{"graph_version":"eu-osm-corridor-20261108-56f41ba47f7c-v2","network_release_id":"2026110803"}},"request_id":"w17-resolve-409"}}
```

**503 known pack without graph:** тот же корректный request, EU не зарегистрирован в registry, но pack известен по catalog:

```json
{"error":{"code":"service_unavailable","message":"Routing snapshot is not loaded","details":{"reason_code":"graph_not_loaded","data_pack":"eu-nl-de-be-2024","retryable":false},"request_id":"w17-resolve-503"}}
```

Unknown pack →404 (`unknown_data_pack`); malformed coordinate / bool / NaN / extra fields →schema 422 (`invalid_request`, `details.errors`, без native call). Resolve требует loaded validated snapshot и active policy; native binary для геометрической привязки не обязателен. Если native нет, resolve может пройти, capabilities.routing будет unavailable, а calculate вернёт явный 503. Никакого Python route fallback.


### 6.5 Совместимость с существующими route/scenario API

В Д2/D3 общий `validate_and_resolve_endpoints(snapshot, request, policy)` должен использоваться и baseline `compare_shortest_route`, и `run_scenario_route`, и отдельным diagnostics controller. Без `scenario_id` старый node-ID request сохраняется. Explicit node IDs проходят canonical/int64/membership validation; произвольная distance policy к ним не применяется, так как исходной coordinate нет.

**Критическая передача №2:** после EU resolve UI сохраняет `node_ids` для отображения/проверки identity, но в старый `/routes/compare` отправляет исходные **координаты**, чтобы `_resolve_destination` сохранил весь набор states. Нельзя отправлять `destination_node_id=node_ids[0]`, нельзя добавлять `destination_node_ids` в текущий RouteCompareRequest без отдельного согласования. Обычный и сценарный запрос повторно валидируют исходные coordinates; клиентскому `valid=true` не доверяют.

Существующий route request пока не передаёт graph identity. Для гонки resolve→route в Д1 подготовить решение с №2: предпочтительно additive `If-Routing-Graph-Version`, `If-Routing-Network-Release`, `If-Endpoint-Policy-Version` headers, одинаковые для baseline/scenario/diagnostics; при заданных несовпадениях 409, при отсутствии сохранить legacy mode и валидировать текущий snapshot. Это **предложение**, не новый принятый header contract; альтернатива — additive expected-context в body с обновлением schemas/consumer/OpenAPI. До принятия UI сверяет ответ graph_version, очищает stale result и повторяет resolve, но это не объявляется server-side защитой от всех identity races.

Сохранить: route shape v2, lowercase error envelope, scenario UUIDs, X-Scenario-Result-ID в success и unreachable, immutable saved GET, directed overlay, zero route с null geometry, risk guards. Невалидная coordinate —422 до native/save; валидные endpoints без пути —404 unreachable по прежней orchestration, а не snap error. После изменения политик уже сохранённый result читается как исторический, не пересчитывается.
