# ML target definition v0

Status: Week 3 MVP target frozen for the first FAF-backed ETL slice. The rule is
proxy-based and must be re-estimated before production use when a larger FAF pack
is available.

Owner: participant №3.

## Target name

`high_impact_proxy`

This target is explicitly proxy-based. It does not claim to predict the actual
delay of a specific truck, shipment, carrier, or driver.

## Unit of observation

One observation represents:

```text
hazard_event x impacted region or road segment
```

Week 3 decision: train and evaluate the MVP at road-edge impact grain first.
Region-level aggregates can be materialized for API/UI reporting, but they are
not the first model target.

## Candidate positive-label rule

A candidate observation is positive when a hazard overlaps a freight-relevant
region or road segment and the estimated freight exposure crosses a documented
threshold.

Candidate features for the threshold:

- exposed tonnage;
- exposed value USD;
- hazard severity;
- affected road-edge count;
- commodity concentration.

Week 3 MVP threshold:

```text
positive when exposed_tonnage >= 100000
or exposed_value_usd >= 200000000
or (hazard_severity >= 0.75 and affected_road_edge_count >= 2)
```

This threshold is intentionally conservative for the tiny dev-mini/W3 staging
pack: it marks the current `haz-1` example as high impact after both FOOD and
CHEM flows are counted once for the baseline route.

Negative examples are hazard × road-edge observations with a valid overlap
calculation that do not satisfy the positive rule. Unknown exposure, unresolved
connectors, missing routes, or unsupported currencies are excluded from training
instead of being silently labelled negative.

Observation time is the hazard `start_at`. Feature cutoff time is also
`start_at`: predictive features must be available at or before that timestamp.

Excluded leakage fields:

- post-event loss estimates;
- manually edited exposure labels;
- route assignment status produced after the target window;
- future hazard end time when it is not known at observation time;
- downstream emergency/declaration outcomes.

## Known unavailable data

The project does not currently have reliable labels for:

- actual shipment delay per truck;
- carrier rerouting choices;
- private fleet telemetry;
- incident-level economic losses tied to a specific freight flow.

The MVP model must describe itself as risk/exposure prioritization until better
ground truth exists.

## Week 1 acceptance

- The target name is stable enough for API and fixture naming.
- The target is documented as a proxy.
- The final labeling rule remains open until real-data EDA.

## Week 2 acceptance

- No synthetic labels are invented only to satisfy the API.
- Model-readiness depends on the Week 3 data pack and documented EDA threshold.
- The API may expose fixture risk values for bootstrap contracts, but model
  training/evaluation must not treat them as ground truth.

## Week 3 acceptance

- First MVP grain: road-edge impact.
- Positive and negative label rules are explicit.
- Observation time and feature cutoff time are explicit.
- Leakage fields are excluded.
- Known biases remain documented below instead of hidden in the model name.

## Known biases

- FAF-style public freight flows are aggregated; they do not describe individual
  shipments, carriers, or private rerouting choices.
- The current dev-mini pack is too small to estimate robust percentiles.
- Exposure is sensitive to zone connector policy and route assignment version.
- Missing value/currency fields must not be summed into comparable economic loss.
