# EU risk-feature applicability

The EU road graph and analytics are available independently of ML. A routable
graph does not provide an accepted EU training dataset or calibrated model.

| Required input | Available evidence | Remaining constraint |
|---|---|---|
| Event type, time, severity and geometry confidence | GDACS events and centroids | Centroids do not establish road impact or flood extent |
| Impact calculation and version | No accepted EU event–edge feature calculation | An absent calculation is not a valid empty result |
| Road class, length and graph/network identity | Pinned EU OSM corridor | Use this graph's identity; do not copy US feature rows |
| Edge freight load, release, assignment and observation period | Annual country-level Eurostat flows | Country totals do not establish pre-event edge loads |
| Monetary value | Unavailable in this Eurostat selection | Preserve NULL; do not infer USD or zero |
| Commodity categories | Selected GT01 / GT04 mappings | Match the exact source release and period |
| Freight-feature availability | Annual 2024 freight, July 2024 events | Full-year totals are not established as available at event start |
| Trained model and calibration | Synthetic dev-mini artifact only | No real EU predictive-quality claim or automatic geographic transfer |

The PostgreSQL feature adapter supports approved dev-mini inputs. EU risk
inference is explicitly unavailable even when shortest routing and analytics work.

A future EU model requires historical pre-event features, reviewed road-impact
and freight assignment, consistent source/graph/impact identities, temporal
evaluation, calibration assessment, and independent validation. See
[ML validation requirements](../../README-ML.md#requirements-for-real-world-validation).
