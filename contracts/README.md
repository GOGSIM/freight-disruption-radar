# Contracts

После появления FastAPI единственным schema source of truth для REST API является Pydantic → OpenAPI.

`examples/` содержит versioned bootstrap/mock payloads. Frontend в `VITE_API_MODE=mock` использует их через MSW. CI должен валидировать примеры против актуального OpenAPI, когда соответствующие endpoints появятся.

Python ↔ C++ batch-граница для дорожного графа зафиксирована в
[`graph-snapshot-v0.md`](graph-snapshot-v0.md).

Публичный GraphLoader API, ошибки, ownership памяти и правила атомарности
зафиксированы в [`graph-loader-v0.md`](graph-loader-v0.md) и реализованы в
`cpp-router/src/graph_loader.cpp`.
