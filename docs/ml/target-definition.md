# ML target definition v0

Status: Week 2 accepted proxy target. Freeze the final label threshold no later
than the end of Week 3 after real-data EDA.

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

Week 2 decision: keep this as a proxy risk/exposure target and do not implement
a fake classifier before real FAF, OSM, and hazard data are loaded. The final
Week 3 definition must choose whether the MVP model is trained at road-edge
level, region level, or both with separate datasets.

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

The threshold is not frozen in Week 1. It must be selected during EDA after real
FAF, OSM, and hazard data are available.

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
