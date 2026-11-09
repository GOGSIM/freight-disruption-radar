# Route risk diagnostics v1 — participant №2, W12

Additive proposal for joint №1/№3 review; old route-result-v2 and W11 APIs stay
unchanged. `POST /api/v1/routes/compare-diagnostics` accepts the existing
RouteCompareRequest. No client probabilities or model artifact paths are accepted.

The server captures the graph and one trusted prediction batch, validates original
prediction IDs before dictionary conversion, then runs a single native comparison.
Baseline uses model/base only; scenario uses manual > model > base and excludes
blocked directed edges. The two shortest variants optimize distance; the two
safest variants optimize sum(distance * (1 + lambda * effective_risk)).

Response version is `route-risk-diagnostics-v1`. A calculation UUID, canonical
SHA-256 batch fingerprint and graph/network/model/context identify the entire
pair. Fingerprint v1 is SHA-256 of UTF-8 JSON with sorted keys, compact separators,
no nonfinite values, and predictions ordered by numeric signed-int64 ID. It
includes the captured prediction metadata and probabilities. It identifies this
captured batch, not a registry entry, calibration or missing feature lineage.
Unknown source-release/feature-calculation/calibration/registry metadata is null;
lineage is explicitly incomplete. This does not enable DB-dashboard/EU ML.

`baseline` and nullable `scenario` each contain `comparison` (old response shape,
or null if unreachable), `status` (`ok`/`unreachable`), and `segments` keyed by
shortest/safest. Unavailable safest has no segments. Every traversed occurrence
has ordinal, canonical string edge/from/to IDs, distance, base/model/manual/
effective risk, source (`base`/`model`/`scenario`), native objective contribution
and directed segment geometry. Nullable probabilities mean missing; zero is real.
Risk values in trace are the float32 values actually used in native search.
REST aggregate metrics retain six-decimal rounding; clients use 1e-6 tolerance.
No result is silently truncated. Same-node has empty segments, geometry=null and
zero metrics. Unreachable has no invented path/trace; baseline remains independent.

Without risk_context the API provides base diagnostics and unavailable safest.
With risk_context, predictions must match requested pack/graph/hazard/impact/model.
Partial/ready-empty prediction inherits base; unavailable inference fails explicitly.
Unknown/duplicate/nonfinite IDs/values are rejected before any search, even zero
routes. Current risk capability remains dev-mini; no EU inference/manual risk.

Scenario calls require the existing local-only write gate and immutable published
scenario identity. Their complete envelope is persisted in existing scenario_results
JSON, including the captured pair and metadata. The existing GET result endpoint
returns it verbatim; reading never reruns inference. No new DB schema is introduced.
`X-Scenario-Result-ID` identifies the persisted record. HTTP 200 can contain an
unreachable scenario paired with a valid baseline; this differs explicitly from
the unchanged old compare endpoint's HTTP 404. Unknown entities: 404; invalid input:
422; context drift: 409; missing binding/artifact/database: 503.

Explanation capability is explicitly unavailable until №3 supplies its accepted API
and №1 Risk Factors integration. No SHAP values or guessed links are produced.
The captured context and per-edge model value are supplied for that future handoff.
Final-model/calibration/scientific acceptance remains open; W7 synthetic inference
proves engineering integration only.

Native `RouterGraph.compare_diagnostics(source, targets, model_ids, model_risks,
manual_ids, manual_risks, blocked_ids, risk_lambda)` returns four nested route/trace
results. Inputs are validated/copied before GIL release; graphs/batches are immutable
for all searches. Old scenario_path/scenario_overlay_path remain the same descriptor.
