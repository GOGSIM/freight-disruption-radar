# ML target: high_impact_proxy

## Purpose and observation unit

One labeled observation is a hazard event × directed road edge at the event
start time. The binary proxy supports potential-impact prioritization. It is
not observed shipment delay, carrier loss, or accident probability.

## Frozen label rule

A valid observation is positive when:

```text
exposed_tonnage >= 100000
or exposed_value_usd >= 200000000
or (hazard_severity >= 0.75 and affected_road_edge_count >= 2)
```

A negative has a valid impact/exposure calculation that does not satisfy this
rule. Unknown exposure, missing routes or unsupported monetary comparisons
must not silently become negative labels.

The [typed schema](../../ml/features/schema.py) recomputes the rule when
validating labels. Target construction fields are excluded from predictors.

## Temporal and scientific limits

Observation time and feature cutoff are the event start. Pre-event freight
features must have been available at or before that cutoff. Post-event losses,
future outcomes and downstream calculation status are not predictive inputs.

The label shares impact-related ingredients with some predictors. A successful
mechanical leakage check does not remove that dependence or prove upstream
historical availability. The synthetic dataset is too small to establish
real-world forecasting quality.

Feature definitions, exact experiment results, calibration, inference and
requirements for real-data validation are in [README-ML](../../README-ML.md).
