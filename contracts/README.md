# Contracts

После появления FastAPI единственным schema source of truth для REST API является Pydantic → OpenAPI.

`examples/` содержит versioned bootstrap/mock payloads. Frontend в `VITE_API_MODE=mock` использует их через MSW. CI должен валидировать примеры против актуального OpenAPI, когда соответствующие endpoints появятся.

Python ↔ C++ batch-граница для дорожного графа зафиксирована в
[`graph-snapshot-v0.md`](graph-snapshot-v0.md).

Публичный GraphLoader API, ошибки, ownership памяти и правила атомарности
зафиксированы в [`graph-loader-v0.md`](graph-loader-v0.md) и реализованы в
`cpp-router/src/graph_loader.cpp`.

Публичный shortest-path result и стабильные статусы определены в
[`route-result-v0.md`](route-result-v0.md).
Week 5–6 risk metrics, risk field и A* correctness boundary описаны в
[`route-result-v1.md`](route-result-v1.md). Текущий pybind payload находится в
`examples/route-result.json`; исторический v0 сохранён отдельно как
`examples/route-result-v0.json`.
Week 7 risk-aware objective, shortest/safest comparison и граница
model-risk → native router зафиксированы в
[`route-result-v2.md`](route-result-v2.md).

`examples/risk-predict-request.json` и `examples/risk-predict-response.json` фиксируют пакетный
Week 6–7 REST-контракт edge-risk inference. Клиент передаёт только идентичность набора, hazard и
impact/model versions; готовые признаки от клиента запрещены.

Request-scoped Python → C++ overlay зафиксирован в
[`risk-overlay-v1.md`](risk-overlay-v1.md). Несовместимость или отсутствие требуемых native-методов
приводит к явному `503`, а не к Python fallback.

`examples/route-request.json` — стандартный учебный запрос frontend для `dev-mini`.
Lambda передаётся только в `risk_context` вместе с `hazard_id` и `impact_version`;
они соответствуют `data/sample/dev-mini/ml/risk-features-v1.json`. Для другого
графа задайте полный `VITE_MAP_ROUTE_REQUEST` с контекстом его собственного
feature source. Dashboard и карта отправляют один и тот же запрос; дороги
по умолчанию загружаются для его `data_pack`. Настройка и ограничения описаны в
[`week-7-routing-integration.md`](../docs/planning/week-7-routing-integration.md).
