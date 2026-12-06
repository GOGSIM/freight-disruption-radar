# API and integration contracts

The REST schema source of truth is Pydantic → [OpenAPI](openapi-v1.json).
See the [API guide](../docs/api/openapi.md) for request conventions and examples.

## Contracts by responsibility

| Area | Definition |
|---|---|
| Graph snapshot and loading | [Snapshot](graph-snapshot-v0.md) · [Loader](graph-loader-v0.md) |
| Route results and risk metrics | [Current native result](route-result-v2.md) · [REST API](openapi-v1.json) |
| Request-scoped model risk | [Risk overlay](risk-overlay-v1.md) |
| Scenario persistence and routing | [Scenario API](scenario-v1.md) · [Routing](scenario-routing-v1.md) · [Overlay](scenario-overlay-v1.md) |
| Captured prediction explanations | [Explanations](risk-explanations-v1.md) |
| Route diagnostics and identity | [Diagnostics](route-risk-diagnostics-v1.md) |
| Freight exposure | [Exposure](freight-exposure-v1.md) |
| Synthetic analytics | [MVP](mvp-v1.md) |
| Address search, capabilities and coordinate resolution | [Geocoding guide](../docs/api/geocoding.md) |

The version suffix identifies a contract format. Earlier route-result formats
remain available for compatibility with their named examples and consumers;
they are not alternative descriptions of the current HTTP API.

## Fixtures and consumers

[examples](examples/) contains request/response fixtures and explicitly named
historical formats. [drafts/examples](drafts/examples/) retains the geocoding,
capabilities, and endpoint-resolution fixtures read by regression tests.

Fixtures establish payload shape, not live provider availability or production
policy approval. Compare a fixture with the matching schema, graph, model, and
data-pack identity before using it as an example.

Unknown hazard severity and monetary values remain nullable when the schema
permits them. Missing dependencies produce explicit errors rather than mock
success. A completed calculation with zero affected edges is distinct from an
absent or incomplete calculation.

Database calculation and lineage semantics are documented in the
[impact guide](../database/docs/week-6-calculation.md) and
[data dictionary](../database/docs/week-15-data-dictionary.md).
ML methodology and configuration are in [README-ML](../README-ML.md).
