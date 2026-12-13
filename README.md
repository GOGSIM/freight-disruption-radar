<div align="center">

<img src="docs/images/brand/freight-radar-mark.svg" alt="Freight Disruption Radar: freight truck, route, and radar" width="88" height="88">

# Freight Disruption Radar

**Freight disruption analysis, explainable machine learning, and risk-aware routing**

An educational and research geospatial information system<br>
Geospatial Analytics · Machine Learning · Graph Algorithms · Scenario Analysis

<p>
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&amp;logo=python&amp;logoColor=white" alt="Python" height="28">
  <img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&amp;logo=fastapi&amp;logoColor=white" alt="FastAPI" height="28">
  <img src="https://img.shields.io/badge/C%2B%2B20-00599C?style=for-the-badge&amp;logo=cplusplus&amp;logoColor=white" alt="C++20" height="28">
  <img src="https://img.shields.io/badge/PostGIS-4169E1?style=for-the-badge&amp;logo=postgresql&amp;logoColor=white" alt="PostgreSQL and PostGIS" height="28">
</p>
<p>
  <img src="https://img.shields.io/badge/scikit--learn-F7931E?style=for-the-badge&amp;logo=scikitlearn&amp;logoColor=white" alt="scikit-learn" height="28">
  <img src="https://img.shields.io/badge/XGBoost-274E40?style=for-the-badge" alt="XGBoost" height="28">
  <img src="https://img.shields.io/badge/MapLibre-396CB2?style=for-the-badge&amp;logo=maplibre&amp;logoColor=white" alt="MapLibre" height="28">
  <img src="https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&amp;logo=docker&amp;logoColor=white" alt="Docker Compose" height="28">
</p>

**English · [Русский](README-ru.md) · [ML deep dive →](README-ML.md)**

**[Quick start](#quick-start)** · [Explore the interface](#interface-tour) · [Read the ML study](README-ML.md)

</div>

---

| **3 territories** | **3 workspaces** | **11 ML features** | **One-command launch** |
|:---:|:---:|:---:|:---:|
| Demo · Houston · Europe | Route · Scenarios · Analytics | Versioned edge-risk pipeline | Docker Compose |

**Freight Disruption Radar** brings road networks, freight flows, and hazardous events into a single system. Users can inspect threats on a map, compare the shortest route with a risk-aware alternative, and explore how road closures affect connectivity.

The ML component estimates the probability of a **high-impact proxy label** for an event–road-edge pair. Predictions feed into the graph routing engine; data identity, model version, and explanations remain part of the calculation context. Results can be inspected on the map, compared across scenarios, and reproduced.

| Objective | Implemented result |
|---|---|
| Connect heterogeneous data | Versioned roads, freight flows, boundaries, and events, with spatial processing in PostGIS |
| Estimate road-edge risk | An ML pipeline covering features, leakage checks, training, model comparison, inference, and explanations |
| Incorporate risk into route choice | A native C++ engine with Dijkstra, A*, and a separate risk-aware search strategy |
| Explore intervention effects | Immutable road-closure and manual-risk scenarios, with baseline-versus-modified route comparison |
| Make results verifiable | API contracts, data provenance, artifact checks, automated tests, and browser acceptance |

[![Route comparison interface showing a synthetic risk-aware example](docs/review/pr73-final-participant-3-2026-12-05/a27/route-risk-1280.jpg)](docs/review/pr73-final-participant-3-2026-12-05/a27/route-risk-1280.jpg)

*Demonstration graph: the shortest route is 3 km; the risk-aware route is 3.6 km. The geometry, events, and ML scores in this example are synthetic. The basemap is OpenStreetMap.*

## Contents

- [Project overview](#project-overview)
- [System capabilities](#system-capabilities)
- [Interface tour](#interface-tour)
- [Data and geographic coverage](#data-and-geographic-coverage)
- [Machine learning](#machine-learning)
- [Routing and scenarios](#routing-and-scenarios)
- [Architecture](#architecture)
- [Results and verification](#results-and-verification)
- [Quick start](#quick-start)
- [Documentation and repository structure](#documentation-and-repository-structure)
- [Team and data attribution](#team-and-data-attribution)

## Project overview

### The problem

The shortest route does not account for a road segment being exposed to a hazardous event or carrying a substantial freight load. Road, freight, and hazard datasets also differ in geographic resolution, observation period, and reliability. Displaying overlapping map layers alone does not establish a sound basis for comparing route alternatives.

**The project goal** is to build a reproducible decision-support prototype: acquire and spatially reconcile data, estimate risk, calculate an alternative route, and explain the result to the user.

### Research framing

The system connects three levels of analysis:

1. **Geospatial analysis:** identify roads and freight flows associated with an event, while preserving information about data coverage.
2. **Machine learning:** estimate a high level of potential edge impact using features available at the event observation cutoff.
3. **Graph optimization:** incorporate risk into path cost and compare the resulting route with the physically shortest path.

The main contribution is an operational integration of these levels with explicit data and calculation identities. The system supports education, method demonstrations, and reproducible scenario experiments.

### Key concepts

| Concept | Meaning in this project |
|---|---|
| **Hazard** | An event with a source, time, geometry, and severity information |
| **Exposure** | Freight associated with affected road segments under a specified route-assignment method; it is not observed loss |
| **Proxy target** | A computed high-impact indicator used because observed shipment delays and losses are unavailable |
| **Edge risk** | A score attached to a directed graph edge; it may come from a model, the base graph, or a user override |
| **Risk-aware route** | A path minimizing a cost that combines distance and risk under a selected risk weight |
| **Data provenance** | Source, release, period, checksum, and the connection between input data and derived results |

## System capabilities

The application has three workspaces sharing one map and a geographic data-pack selector.

| Workspace | User capabilities |
|---|---|
| **Route** | Select endpoints, load a verified educational example, compare shortest and risk-aware routes, inspect distances and aggregate risk, and open edge diagnostics |
| **Scenarios** | Block directed edges, override risk, select an area with a polygon, recalculate and compare routes, save a result, and reopen it by link |
| **Analytics** | Inspect freight flows, commodity categories, events, and boundaries; select a consistent data snapshot, inspect tables, and review source and coverage information |

The map displays layers available for the selected territory: roads, routes, hazards, freight zones, and scenario changes. The interface supports desktop, tablet, and mobile layouts, keyboard operation, and polygon controls on narrow screens.

Address search through **Photon** and coordinate-to-graph resolution are separately configured capabilities. Both are off in the default quick start; the educational example uses node IDs. Enabling them requires an explicit policy defining geographic bounds and maximum snap distance. See the [geocoding guide](docs/api/geocoding.md).

## Interface tour

These screenshots show the running application without requiring a local installation. The interface is in Russian; the same map serves all three workspaces. The synthetic Demo route is shown above; the examples below cover real road networks, scenario comparison, and analytics.

Map credits: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright); **© EuroGeographics for the administrative boundaries** supplied by GISCO. GISCO administrative boundaries are subject to [non-commercial use and attribution conditions](https://ec.europa.eu/eurostat/web/gisco/geodata/administrative-units); publishing this educational project does not remove those conditions. Source datasets retain their respective terms.

*Click any screenshot to inspect it at full resolution.*

### Houston: routing on city streets

[![Houston workspace with a calculated 1.08 km route on the pinned OpenStreetMap downtown network](docs/images/interface/houston-route.jpg)](docs/images/interface/houston-route.jpg)

*A calculated **1.08 km** route through the Houston downtown extract. The panel shows the route result and layer controls. This pack uses a real OSM road graph; its displayed base risk is not an ML prediction, and a real-data risk model has not been accepted.*

### Europe: a cross-border route

[![European workspace showing a calculated 456.83 km route from Rotterdam to Frankfurt am Main](docs/images/interface/europe-route.jpg)](docs/images/interface/europe-route.jpg)

*Rotterdam → Frankfurt am Main: **456.83 km** on the prepared NL–DE major-road corridor. The orange line is the calculated route; the road network and geographic context remain visible. Houston and Europe examples use graph node IDs, so address search is not required. EU ML risk is unavailable.*

### Scenarios: before and after a closure

[![Scenario workspace comparing the original 3 km route with a 3.6 km detour after closing a directed edge](docs/images/interface/scenario-comparison.jpg)](docs/images/interface/scenario-comparison.jpg)

*Closing directed edge **101** changes the Demo shortest route from **3 km to 3.6 km**. Reference cards and the dashed original route remain available for comparison; the closed segment is red and the selected detour is orange. The scenario and its calculation result have been saved. This example uses synthetic geometry and risk scores.*

### Analytics: freight flows and events

[![EU analytics showing 44000 tonnes of freight, three GDACS events, commodity totals, and geographic layers](docs/images/interface/europe-analytics.jpg)](docs/images/interface/europe-analytics.jpg)

*The EU workspace combines the map, commodity filter, summary cards, and freight breakdown. The selected Eurostat dataset contains **44,000 tonnes**, including **13,000 tonnes of Food**, for 2024 NL → DE freight carried by Belgian operators. Three GDACS event centroids are shown; they are not flood extents. Unknown monetary values remain “No data”; these totals do not represent all NL–DE freight or measured disruption losses.*

<table>
<tr>
<td width="50%" align="center">
<strong>Inspect edge-risk diagnostics</strong><br><br>
<a href="docs/images/interface/risk-diagnostics.jpg"><img src="docs/images/interface/risk-diagnostics.jpg" alt="Demo edge diagnostics showing base, model, manual, and effective risk with their source" width="100%"></a>
<p><sub>Lengths, model scores, effective risk, and provenance for each directed edge.</sub></p>
</td>
<td width="50%" align="center">
<strong>Understand the data context</strong><br><br>
<a href="docs/images/interface/data-context.jpg"><img src="docs/images/interface/data-context.jpg" alt="Data information dialog explaining the Demo graph, risk objective, and limitations" width="100%"></a>
<p><sub>Territory coverage, routing semantics, synthetic data, and interpretation limits.</sub></p>
</td>
</tr>
</table>

Both views use the synthetic Demo pack. The diagnostics explicitly report incomplete lineage and unconfirmed SHAP explanations for this calculation; displaying edge scores does not certify explanation completeness or real-world predictive quality.

<details>
<summary><strong>More views: detailed tables and mobile controls</strong></summary>

The detailed table uses the same commodity filters as the summary and keeps unavailable monetary values explicit.

[![Detailed EU freight table with 31000 tonnes of agricultural products and 13000 tonnes of Food](docs/images/interface/analytics-table.jpg)](docs/images/interface/analytics-table.jpg)

On mobile, the work panel can be collapsed to expose the map. Polygon selection keeps its **Finish polygon** and **Cancel** controls on the map. Both mobile examples below show the synthetic Demo pack.

<p align="center">
  <a href="docs/review/pr73-final-participant-3-2026-12-05/a27/route-map-390.jpg"><img src="docs/review/pr73-final-participant-3-2026-12-05/a27/route-map-390.jpg" width="280" alt="Mobile Demo route with the work panel collapsed and the map visible"></a>
  <a href="docs/review/pr73-final-participant-3-2026-12-05/a27/drawing-390.jpg"><img src="docs/review/pr73-final-participant-3-2026-12-05/a27/drawing-390.jpg" width="280" alt="Mobile polygon selection with visible Finish polygon and Cancel controls"></a>
</p>

</details>

[↑ Back to top](#freight-disruption-radar)

## Data and geographic coverage

Synthetic examples, real road graphs, and external analytics are kept distinct. Each pack defines which functions and conclusions it supports.

| Data pack | Contents and scale | Supported result |
|---|---|---|
| **Demo — `dev-mini`** | 6 nodes, 12 directed edges, synthetic freight and hazards, and 15 historical ML observations | An integrated demonstration of analytics, ML, routing, and scenarios |
| **Houston — `osm-houston-downtown`** | A pinned real OSM downtown extract, restricted to a 350-node component | Road routing and scenario calculations; a real-data risk model has not been accepted |
| **Europe — `eu-nl-de-be-2024`** | An OSM major-road corridor NL–DE with 148,844 graph states and 162,787 directed transitions; Eurostat, GISCO, and GDACS data | Routing, scenarios, and real-source analytics; EU ML risk is unavailable |

The European graph preserves direction and prepared turn restrictions. Its states and transitions are routing elements and must not be interpreted directly as counts of intersections or physical roads.

### External sources

| Source | Role | Interpretation |
|---|---|---|
| **OpenStreetMap** | Road topology, direction, and geometry | Pinned snapshots; vehicle access to individual premises and HGV suitability are not independently validated |
| **Eurostat — `road_go_cta_gtt`** | Annual NL → DE freight for 2024, categories GT01 and GT04 | 44,000 tonnes carried by Belgian operators, rather than all freight between the two countries |
| **GISCO 2024** | NL and DE country polygons | Administrative boundaries used for analytics, rather than event-impact footprints |
| **GDACS** | Three selected flood events in NL/DE/BE in July 2024 | Geometries are event centroids, rather than flood extents |

Freight and hazard adapters include FAF, Eurostat, and GDACS. ETL normalizes records, preserves source and release identity, and verifies manifests and checksums. Reimporting pinned inputs preserves release consistency and does not duplicate freight flows or events.

Unknown EU monetary values remain `NULL`; missing values are not interpreted as zero loss. An annual country-level freight total is not assigned to a road edge without an explicit calculation, nor assumed to have been available before an event.

Source definitions and the pinned archive are documented in the [EU source guide](docs/etl/demo-sources.md) and [data-pack manifest](contracts/data-packs/eu-nl-de-be-2024/manifest.yaml).

## Machine learning

The ML component is a reproducible pipeline connected to the API and router. It covers feature preparation, temporal availability checks, model comparison, artifact persistence, online/batch inference, and per-prediction explanations.

**[README-ML.md](README-ML.md)** provides the detailed methodology, model configuration, equations, evaluation, reproduction commands, and limitations.

### Prediction task and target

One observation is a **`hazard_event × road_edge`** pair at the event start time. The binary classifier predicts the probability of the positive **`high_impact_proxy`** class.

The frozen positive-label rule is:

```text
exposed_tonnage >= 100,000 tonnes
OR exposed_value_usd >= 200,000,000 USD
OR (hazard_severity >= 0.75 AND affected_road_edge_count >= 2)
```

The label supports impact prioritization. It does not measure a specific truck's delay, a carrier's realized losses, or accident probability. The `target_*` fields used to construct labels are excluded from the predictor allowlist. See the [target definition](docs/ml/target-definition.md).

### Features and preprocessing

The **`risk-features-v1`** schema contains 11 input features:

| Group | Features | Meaning |
|---|---|---|
| Event | `hazard_type`, `hazard_severity`, `geometry_confidence`, `event_month` | Type, intensity, geometry confidence, and seasonal context |
| Spatial impact | `impact_method`, `buffer_m` | Method of associating the event with roads and its buffer size |
| Road | `road_class`, `edge_length_m` | Directed segment class and length |
| Pre-event freight load | `baseline_tonnage`, `baseline_value_usd`, `commodity_count` | Freight volume, value, and diversity available before the event |

Missing numeric values use training-partition medians; categorical features use deterministic **one-hot encoding**. Logistic Regression also applies **StandardScaler**. Preprocessing is fitted on the appropriate training partition and saved with the estimator.

**Data leakage checks** cover predictor selection, schema consistency, and temporal constraints. In particular, `freight_feature_at ≤ feature_cutoff_at`, with the cutoff equal to observation time. Post-event information is not accepted as a pre-event feature. All rows for an event remain in the same partition.

### Experiment and model comparison

The committed dataset contains **15 synthetic observations: 7 positive and 8 negative**, covering January 2025 through March 2026. A chronological, unshuffled **grouped temporal split of 60/20/20** is used:

| Partition | Observations | Positive / negative | Purpose |
|---|---:|---:|---|
| Train | 9 | 4 / 5 | Fit candidate models and preprocessing |
| Validation | 3 | 2 / 1 | Compare candidates |
| Test | 3 | 1 / 2 | Evaluate the selected model |

The candidates are **Logistic Regression**, **Random Forest**, and **XGBoost**, with `random_state = 42` and [versioned configuration](ml/configs/week-6-7-v1.json). Selection maximizes validation **Average Precision (AP)**, then minimizes **Brier score**, with a fixed candidate order for remaining ties. The winner is refitted on Train + Validation and evaluated on the held-out Test partition.

| Candidate | Validation AP ↑ | Validation Brier ↓ | Validation ROC AUC ↑ |
|---|---:|---:|---:|
| **Logistic Regression** | **1.000000** | **0.002498** | **1.000000** |
| Random Forest | 1.000000 | 0.007770 | 1.000000 |
| XGBoost | 0.666667 | 0.271600 | 0.500000 |

**Logistic Regression was selected:** its AP tied with Random Forest, while its Brier score was lower. On the **three** held-out test observations, the selected model achieved **AP = 1.0 · ROC AUC = 1.0 · Brier score ≈ 0.000412**.

- **Average Precision** summarizes positive-example ranking through precision and recall; higher is better.
- **Brier score** is the mean squared probability error; lower is better. A low score alone does not establish probability calibration.
- **ROC AUC** measures class separation by model score; higher is better.

> **Interpreting these results.** The metrics verify pipeline behavior on a small controlled example. Three test observations cannot establish reliable generalization. The proxy label also shares related impact information with some predictors. AP = 1.0 here does not mean “100% accuracy on real freight operations” or establish that Logistic Regression outperforms the alternatives on other datasets.

The numbers were reproduced on **6 December 2026** in a disposable, offline Linux container using scikit-learn 1.9.1 and XGBoost 3.2.0. Baseline predictions matched the application's artifact on all 15 observations within `1e-12`. The Docker build trains the Logistic Regression baseline; the three-candidate comparison is a separate reproducible experiment with the same winner.

### Inference, explanations, and model identity

| Component | Implemented behavior |
|---|---|
| **Model artifact** | `model.joblib` stores preprocessing and estimator; metadata records schema/config/model versions, feature order, dataset and artifact checksums, and the training report |
| **Online inference** | The model loads at startup. Requests do not train models; the backend obtains features rather than accepting arbitrary client feature vectors |
| **Batch inference** | Multiple hazard contexts, identity checks, and result fingerprints; a completed empty calculation differs from an absent or incomplete calculation |
| **Explainability** | Feature contributions and a base value: additive Logistic Regression explanations on the log-odds scale, and Tree SHAP for tree models, with explicit method and output scale |
| **Graph integration** | Probabilities in `[0, 1]` form a request-scoped `EdgeId → probability` overlay; graph/model/feature/impact identity is checked before use |
| **Compatibility failures** | Missing real-data models are not replaced with the demo artifact; incompatible or unavailable artifacts produce explicit errors |

Explanations describe the model output. Calibration, manual scenario overrides, and graph base risk retain their own meanings and are not presented as ML feature contributions.

The Linux demo model is `logistic_regression-risk-features-v1-dcba55ddd2bb`. Its identity depends on the dataset byte checksum; LF/CRLF differences can change the identifier despite identical normalized content. See the [model card](docs/ml/model-card-dev-mini.md) for identity policy and limitations.

### Evaluation on real data

A separate Houston pipeline implements external export/manifest validation, four chronological **Train / Calibration / Validation / Test** partitions, **Platt calibration**, threshold selection by validation F1, and held-out AP, Brier, ROC AUC, precision, recall, and F1. Validation-only error analysis supports investigation without tuning on test data.

This is an implemented evaluation framework; an accepted real-Houston training result is not part of the current demonstration. There is also no accepted EU model: annual country-level freight totals cannot be treated as pre-event edge loads without additional evidence. The synthetic model is not automatically transferred to another geography.

Applied validation requires representative historical observations, independent ground truth, pre-event predictors, calibration assessment, and evaluation on new periods and territories.

## Routing and scenarios

### How predictions affect route choice

Roads form a directed graph. **Dijkstra** or **A\*** finds the physically shortest path; the risk-aware strategy uses Dijkstra search with a different permitted-edge cost:

$$
c(e) = d(e)\,\bigl(1 + \lambda\,r(e)\bigr),\qquad \lambda \geq 0.
$$

Here $d(e)$ is length in metres, $r(e)$ is effective edge risk in `[0, 1]`, and $\lambda$ is the selected risk weight. Increasing the weight can favor a longer route. Returned distance remains physical path length; objective cost is not reported as kilometres or travel time.

The precedence is **closure excludes an edge; otherwise manual risk → ML prediction → graph base risk**. Missing model coverage does not establish zero risk. An unavailable ML context is shown explicitly.

Route-level risk is the length-weighted mean of edge scores; maximum edge risk is reported separately. The weighted mean is not the probability of an entire route failing.

### Control example

For Demo nodes `1 → 6`, the standard ML context, and `λ = 2`:

| Route | Distance | Weighted risk score | Maximum edge risk |
|---|---:|---:|---:|
| Shortest | 3.0 km | ≈ 0.72 | ≈ 0.87 |
| Risk-aware | 3.6 km | ≈ 0.18 | ≈ 0.20 |

The alternative is **20% longer** in this educational example. The lower score demonstrates the selected objective's effect; it is not an observed reduction in accidents or losses.

### Scenario analysis

Scenarios add closures and manual risk overrides on top of the original graph. Each overlay belongs to a calculation and does not mutate the graph shared by other requests. Polygon selection identifies candidate edges; users inspect and apply changes.

Saved scenarios and results are immutable: edits create a new copy, and opening a saved result does not trigger a hidden recalculation. The system distinguishes an unreachable path, invalid endpoints, an unavailable model, and a successful zero-length route.

See the [routing guide](docs/routing/algorithms.md) for algorithms, numerical behavior, and independent oracle checks, and the [scenario contract](contracts/scenario-v1.md) for saved-state semantics.

## Architecture

```mermaid
flowchart TD
    S["Sources / snapshots"] --> E["ETL / provenance"]
    E --> D[("PostgreSQL / PostGIS")]
    D --> M["ML: features, training, inference"]
    D --> A["FastAPI · contracts · scenarios"]
    M -->|risk overlay| R["C++ / pybind11 · routing"]
    A <--> R
    A <--> U["Web UI / MapLibre"]
```

| Layer | Technologies and responsibility |
|---|---|
| **Data** | PostgreSQL, PostGIS, SQL, Alembic — source releases, spatial relations, freight flows, scenarios, and results |
| **ETL** | Python — providers, manifests, checksum validation, normalization, and repeatable loading |
| **ML** | scikit-learn, XGBoost, SHAP, NumPy, joblib — features, training, evaluation, and inference |
| **Router** | C++20, pybind11, CMake — graph, Dijkstra/A*, risk-aware search, and diagnostics |
| **API** | FastAPI, Pydantic, OpenAPI — validation, identity reconciliation, errors, and orchestration |
| **Interface** | JavaScript ES modules, MapLibre GL, nginx — shared map, forms, route comparisons, and analytics |
| **Delivery and testing** | Docker Compose, GitHub Actions, pytest, Catch2, browser scenarios — repeatable startup and regression testing |

Python handles data, ML, and orchestration; C++ performs path search. API contracts associate calculations with graph, model, impact-calculation, and data-pack versions.

## Results and verification

### Functional results

| Area | Verified result |
|---|---|
| Integrated demonstration | Data → ML inference → native route → map, with scenario and result persistence |
| Demo analytics | A consistent synthetic freight snapshot totaling **150,000 tonnes** |
| EU analytics | **44,000 tonnes**, including **13,000 tonnes** of Food; 2 country zones and 3 GDACS events; unknown monetary value preserved |
| Repeatable startup | One-command build and checks; repeat import and stop/restart preserve data |
| ML reproducibility | Versioned features and artifacts, a temporal split, reproduced metrics, and matching baseline/inference predictions |
| User interface | Three workspaces and a shared map; independent desktop/tablet/mobile visual acceptance, including polygon controls at 320 px |

### Routing experiment

Dijkstra and A* were compared on pinned EU control directions using **3 warmups and 30 measurements per algorithm and case**, in both execution orders. Correctness checks passed for all **900 measured calls** across EU and Demo cases.

In that experiment, A* median runtime was **0.167–0.883 of Dijkstra's**, while expanded-node counts were **0.177–0.633 of Dijkstra's**. This compares algorithms on the same inputs, rather than performance across software revisions. Measurements cover native search/pybind rather than HTTP or data loading, on Windows 11 / Python 3.12.14 / GCC 16.1.0 Release; they are not a service-latency guarantee.

The [benchmark report](docs/benchmarks/week-16-router.md) provides methodology, machine-dependent results, raw 30-sample series, and P95 calculation rules.

### Quality assurance

Checks exercise system layers independently:

- **Unit and contract tests:** feature validation, leakage, model training/loading, API/OpenAPI, frontend state, and native numeric boundaries.
- **Independent algorithm checks:** a Floyd–Warshall oracle on control graphs, directionality, closures, and zero-length paths.
- **DB integration:** clean migrations, constraints, SQL aggregates, repeat import, restore, and immutable saved results.
- **End-to-end:** frontend origin → nginx → API → PostGIS/native, clean Docker startup, repeated startup, stop, DB-outage recovery, and corrupted-archive rejection.
- **Browser and visual acceptance:** route calculation/selection, scenarios, analytics, responsive layouts, and accessible controls.

The reference run on source `829fe12`, dated 6 December 2026, recorded **825 passed, 119 skipped, 48 subtests**, and 4 warnings in the full Linux Python/native suite; **37 passed** in the Windows launcher/HTTP/freeze suite; **11 Docker lifecycle cases**; and **7 GitHub Actions workflows / 18 jobs — success**. Separate DB/Docker checks cover database-dependent checks skipped in the first suite; overlapping suites are not added together. Current results are available in [GitHub Actions](https://github.com/GOGSIM/freight-disruption-radar/actions).

### Applicability limits

Demonstration readiness establishes system functionality, not applied ML validity on real freight operations. Important limits are:

- Synthetic ML has too few observations and proxy labels to establish real delay or loss prediction.
- Houston/EU road routing does not validate property access, HGV restrictions, or travel time.
- A GDACS centroid does not define a flood footprint; annual Eurostat flows do not identify individual shipment routes.
- Large EU map performance depends on WebGL/GPU, and external OSM tiles need network access.

## Quick start

Start **Docker with Compose**, supporting `--wait` / `--wait-timeout` and Linux containers. From the clone root:

| Windows / PowerShell | Linux / macOS |
|---|---|
| `.\radar.cmd` | `sh ./radar.sh` |

After the build, import, and checks succeed, open **[http://localhost:8080/](http://localhost:8080/)**. No host Python/Node/C++ installation is required.

**First EU import:** the launcher downloads the pinned release archive. If GitHub access or rate limits block the download, provide `GITHUB_TOKEN` with `Contents: read`, or place the pinned `w15-eu-sources.zip` in `data/processed/quickstart/`. Add `basic` to start without that archive. Subsequent full starts reuse the verified cache. The initial build requires internet access.

For the ML demonstration: **Demo → Route → “Заполнить проверенный учебный пример A → Б” → “Построить маршрут”** (the UI currently uses Russian labels). Stop while retaining data: `.\radar.cmd stop` or `sh ./radar.sh stop`.

## Documentation and repository structure

The [documentation index](docs/README.md) lists the maintained guides and verification inputs.

| Topic | Further reading |
|---|---|
| Complete ML methodology | **[README-ML.md](README-ML.md)** — models, evaluation, inference, explanations, reproduction, and limitations |
| ML definitions and code | [Target](docs/ml/target-definition.md) · [Features](README-ML.md#features-and-preprocessing) · [Model card](docs/ml/model-card-dev-mini.md) · [Training/comparison](ml/training/pipeline.py) |
| Calibration and inference | [Houston pipeline](ml/training/week12.py) · [Inference](ml/inference) · [Explanation contract](contracts/risk-explanations-v1.md) |
| Routing | [Algorithms](docs/routing/algorithms.md) · [C++ module/build](cpp-router/README.md) · [Benchmarks](docs/benchmarks/week-16-router.md) |
| Data and import reproducibility | [EU sources](docs/etl/demo-sources.md) · [Manifests](contracts/data-packs/eu-nl-de-be-2024) · [ETL providers](etl/providers) |
| API and integration | [OpenAPI](contracts/openapi-v1.json) · [API guide](docs/api/openapi.md) · [Geocoding/snap policy](docs/api/geocoding.md) |
| Database and scenarios | [Data dictionary](database/docs/week-15-data-dictionary.md) · [Scenario contract](contracts/scenario-v1.md) · [Migrations](migrations) |
| Interface and acceptance | [Frontend](frontend) · [Visual acceptance](docs/review/pr73-final-participant-3-2026-12-05/a27/acceptance.json) |

```text
backend/      FastAPI, services, validation, and API tests
ml/           features → training → evaluation → inference
etl/          providers, normalization, and data loading
cpp-router/   graph algorithms, native bindings, and Catch2 tests
frontend/     unified web interface and map
database/     SQL, spatial data model, and analytics
migrations/   Alembic migrations
contracts/    OpenAPI, schemas, and cross-component contracts
data/         samples, manifests, and pinned data packs
scripts/      bootstrap, checks, and experiment reproduction
docs/         methodology, model card, benchmarks, and review evidence
```

Raw datasets, downloaded ZIPs, model binaries, dumps, and build outputs are not committed. Models are generated from pinned inputs; local Docker volumes retain the database and source cache.

## Team and data attribution

| Participant | Contribution area |
|---|---|
| **1** | PostGIS, data model, SQL analytics, source preparation, and map layers |
| **2** | C++ routing core, pybind11, algorithm verification, routing UI, and performance |
| **3** | FastAPI, ETL, ML pipeline, inference, contracts, and integration checks |

The standard contribution process uses branches, pull requests, cross-component review, passing checks, and another participant's approval. See [CONTRIBUTING.md](CONTRIBUTING.md). Shared frontend changes are reviewed by participants 1/2; database-schema changes by participants 1/3.

Roads: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL. Analytics sources: [Eurostat](https://ec.europa.eu/eurostat), [GISCO](https://ec.europa.eu/eurostat/web/gisco), and [GDACS](https://www.gdacs.org/). GISCO © EuroGeographics; manifests record file-specific terms and identities. Using these sources does not imply provider endorsement.

---

[↑ Back to top](#freight-disruption-radar) · [Русская версия](README-ru.md) · **[ML deep dive →](README-ML.md)**
