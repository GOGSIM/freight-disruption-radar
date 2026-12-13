<div align="center">

<img src="docs/images/brand/freight-radar-mark.svg" alt="Freight Disruption Radar project mark" width="80" height="80">

# Machine Learning in Freight Disruption Radar

**From versioned features to explainable edge scores and risk-aware routes**

Problem formulation · Temporal evaluation · Inference · Explainability · Reproducibility

<p>
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&amp;logo=python&amp;logoColor=white" alt="Python" height="28">
  <img src="https://img.shields.io/badge/scikit--learn-F7931E?style=for-the-badge&amp;logo=scikitlearn&amp;logoColor=white" alt="scikit-learn" height="28">
  <img src="https://img.shields.io/badge/XGBoost-274E40?style=for-the-badge" alt="XGBoost" height="28">
  <img src="https://img.shields.io/badge/NumPy-4D77CF?style=for-the-badge&amp;logo=numpy&amp;logoColor=white" alt="NumPy" height="28">
</p>

**[Project overview](README.md) · [Обзор на русском](README-ru.md) · ML deep dive**

[Model summary](#model-at-a-glance) · [See the integration](#ml-in-the-application) · **[Evaluation](#evaluation-results)** · [Reproduce](#reproduce-the-experiment)

</div>

---

This document describes the ML implementation and its evidence. It distinguishes the model used by the running demonstration from the broader training framework and the requirements for evaluation on real freight operations.

**The deployed demonstration uses Logistic Regression on 15 synthetic observations.** On three held-out test observations it achieves **Average Precision = 1.0, ROC AUC = 1.0, and Brier score ≈ 0.000412**. These results establish a reproducible working example; they are insufficient to establish real-world predictive quality. No accepted real-Houston or EU ML evaluation is published as part of this demonstration.

| **15 synthetic observations** | **11 input features** | **3 candidate families** | **3 held-out test rows** |
|:---:|:---:|:---:|:---:|
| 7 positive · 8 negative | 3 categorical · 8 numeric | LR · Random Forest · XGBoost | Demo evidence only |

## Contents

- [ML in the application](#ml-in-the-application)
- [Model at a glance](#model-at-a-glance)
- [Prediction problem and target](#prediction-problem-and-target)
- [Data and provenance](#data-and-provenance)
- [Features and preprocessing](#features-and-preprocessing)
- [Leakage controls and temporal evaluation](#leakage-controls-and-temporal-evaluation)
- [Models and training](#models-and-training)
- [Evaluation results](#evaluation-results)
- [How well does the model work?](#how-well-does-the-model-work)
- [Calibration and the Houston pipeline](#calibration-and-the-houston-pipeline)
- [Artifacts, identity, and reproducibility](#artifacts-identity-and-reproducibility)
- [Online and batch inference](#online-and-batch-inference)
- [Explaining a prediction](#explaining-a-prediction)
- [From predictions to routes](#from-predictions-to-routes)
- [Reproduce the experiment](#reproduce-the-experiment)
- [Testing and failure diagnosis](#testing-and-failure-diagnosis)
- [Requirements for real-world validation](#requirements-for-real-world-validation)
- [Code and reference documents](#code-and-reference-documents)

## ML in the application

These are actual application screens from the synthetic Demo workflow. They show how edge scores reach route comparison and diagnostics; the evaluation methodology and numerical evidence follow below. The interface currently uses Russian labels.

[![Demo route comparison: 3 km shortest route and 3.6 km risk-aware alternative with synthetic risk scores](docs/review/pr73-final-participant-3-2026-12-05/a27/route-risk-1280.jpg)](docs/review/pr73-final-participant-3-2026-12-05/a27/route-risk-1280.jpg)

*The risk-aware objective selects a longer path with a lower weighted score. Edges without a model prediction inherit base risk, so a displayed route score can combine different sources. The scores are not probabilities of an entire trip failing.*

[![Edge-risk diagnostics for the Demo shortest route, with separate base, model, manual, and effective scores](docs/images/interface/risk-diagnostics.jpg)](docs/images/interface/risk-diagnostics.jpg)

*The shortest-route edges show which model scores are applied. The dialog also reports **incomplete lineage** and **unconfirmed SHAP explanations** for this calculation. A working score-to-route integration does not establish complete explanations or external predictive validity.*

Click either screen for full resolution. [Explore Houston, Europe, scenarios, and analytics →](README.md#interface-tour)

## Model at a glance

| Item | Current implementation |
|---|---|
| Task | Binary classification of high potential impact on a directed road edge |
| Observation | One `hazard_event × road_edge` pair at event start |
| Target | `high_impact_proxy`, derived from a frozen exposure/severity rule |
| Output | A finite positive-class probability in `[0, 1]` for each edge in a supported calculation |
| Deployed demo estimator | `sklearn.linear_model.LogisticRegression` with balanced class weights |
| Other implemented candidates | Random Forest and XGBoost |
| Feature schema | `risk-features-v1`: 3 categorical and 8 numeric predictors |
| Demo dataset | 15 synthetic observations, 15 distinct hazards, 7 positive / 8 negative |
| Demo evaluation | Grouped chronological Train / Validation / Test: 9 / 3 / 3 observations |
| Final demo fit | The selected estimator and preprocessing are refitted on Train + Validation: 12 observations |
| Active Linux model | `logistic_regression-risk-features-v1-dcba55ddd2bb` |
| Routing use | Continuous edge probabilities, without converting them into binary labels |
| Supported default inference | Synthetic `dev-mini` features read from PostgreSQL |
| Real-data status | Houston evaluation framework implemented; real-data scientific acceptance absent. EU ML unavailable |

### Three workflows with different purposes

| Workflow | Command / implementation | Meaning |
|---|---|---|
| Demo baseline | `ml.cli train`, also called by `Dockerfile.api` | Fits Logistic Regression; the Docker build does not run a three-model competition |
| Candidate comparison | `ml.cli compare` | Fits Logistic Regression, Random Forest, and XGBoost, selects on validation, refits the winner, then evaluates test |
| Houston evaluation | `ml.cli week12-final` | Validates an external historical export and uses a separate calibration partition; requires data not supplied by the synthetic fixture |

The baseline and comparison currently produce the same selected estimator and predictions on the pinned fixture. Their identical outcome does not make the workflows interchangeable on arbitrary data.

## Prediction problem and target

The model estimates:

$$
\hat p_{h,e} = P\bigl(Y_{h,e}=1\mid X_{h,e}\bigr),
$$

where $h$ is a hazard, $e$ is a directed road edge, and $X_{h,e}$ contains features available at the observation cutoff. The operational output is an edge score for a particular event context, not a forecast of the next event's occurrence.

### Label construction

The positive class is defined by the following rule:

```python
high_impact_proxy = (
    exposed_tonnage >= 100_000
    or exposed_value_usd >= 200_000_000
    or (hazard_severity >= 0.75 and affected_road_edge_count >= 2)
)
```

The target is derived from `target_exposed_tonnage`, `target_exposed_value_usd`, `target_affected_edge_count`, and severity. A negative observation has a valid impact/exposure calculation that does not satisfy this rule. Missing exposure or an unresolved calculation must not be silently labeled negative.

The [schema](ml/features/schema.py) recomputes the rule when validating a labeled observation and rejects an inconsistent supplied label. The feature builder derives deterministic observation identities and rejects duplicate event–edge contexts and mixed feature schemas.

### Why a proxy is used

The project does not have reliable shipment-level labels for actual truck delay, carrier rerouting choices, private fleet telemetry, or incident losses attributable to a particular freight movement. The proxy provides an explicit, inspectable learning task with known limitations.

The result should therefore be described as **potential impact prioritization**. It is not a calibrated probability of a truck accident, shipment loss, or route failure. Learning a deterministic proxy from related inputs can be useful for testing integration, but it does not demonstrate new knowledge about real disruptions.

## Data and provenance

### Pinned synthetic source

The committed input is [historical-source-v1.jsonl](data/sample/dev-mini/ml/historical-source-v1.jsonl). It is synthetic test data, even though its field names, timestamps, and identifiers resemble a historical export.

| Property | Fixture value |
|---|---|
| Observations / distinct hazards | 15 / 15 |
| Period | 2025-01-01 through 2026-03-01 |
| Class distribution | 7 positive, 8 negative |
| Hazard types | Flood: 6; storm: 5; wildfire: 4 |
| Road classes | Primary: 7; local: 4; secondary: 4 |
| Impact methods | `intersects`: 8; `dwithin`: 7 |
| Missing `baseline_value_usd` values | 0 in this fixture; missing-value handling is exercised separately by tests |

These counts describe the fixture, not the distribution of freight disruptions in any region. The dataset does not establish representativeness, seasonal coverage, or the real prevalence of high-impact events.

### Observation lineage

Each observation records its data pack, hazard and directed edge identifiers, graph and network release, source release IDs, impact version, feature schema, observation time, cutoff, and freight-feature time. Context fields identify and validate the calculation; they are not automatically used as predictors.

The provenance chain is:

```text
source releases → spatial impact / freight assignment → feature observation
               → versioned dataset → trained artifact → prediction batch
               → request-scoped routing overlay → saved result
```

### Real-source data is a separate concern

Real OSM roads, Eurostat flows, GISCO boundaries, and GDACS events are integrated into other parts of the system. Their presence does not make the synthetic ML evaluation a real-data experiment.

In particular, EU freight represents annual BE-reported NL → DE cross-trade. It has no monetary value and does not directly provide event-time edge loads. GDACS centroids do not establish which road segments were flooded. These gaps must be resolved before constructing a valid EU training set.

## Features and preprocessing

### Predictor schema

| Predictor | Type / constraints | Interpretation |
|---|---|---|
| `hazard_type` | Nonempty category | Event type |
| `impact_method` | Nonempty category | Spatial association method, such as intersection or distance buffer |
| `road_class` | Nonempty category | Road class |
| `hazard_severity` | Finite number in `[0, 1]` | Normalized event severity |
| `geometry_confidence` | Finite number in `[0, 1]` | Confidence in the source geometry |
| `buffer_m` | Finite number, `≥ 0` | Spatial buffer in metres |
| `edge_length_m` | Finite number, `> 0` | Directed edge length in metres |
| `event_month` | Integer, `1…12` | Calendar-month feature |
| `baseline_tonnage` | Finite number, `≥ 0`; required in v1 | Pre-event freight load associated with the edge |
| `baseline_value_usd` | Finite nonnegative number or `None` | Comparable pre-event monetary value, when known |
| `commodity_count` | Nonnegative integer; required in v1 | Number of commodity categories associated with the load |

`risk-features-v0` excludes the last three freight predictors. The deployed demonstration uses v1; schema versions cannot be exchanged without a compatible artifact.

### Fields excluded from predictors

The model does not receive target columns, observation IDs, hazard/edge IDs, graph/release IDs, or cutoff timestamps as ordinary predictors. Context fields support validation and lineage. Target construction fields remain available for audit without entering the model matrix.

The forbidden-predictor audit explicitly covers `high_impact_proxy`, the three `target_*` inputs, event end time, post-event loss, and downstream route-assignment status. The actual feature list comes from an allowlist, not from all numeric columns in a source file.

### Transformation sequence

1. Validate typed observations and context before use.
2. Fit numeric medians on the relevant training partition. A numeric predictor with no observed training values causes an error.
3. Sort categorical values observed in that partition and construct deterministic one-hot columns.
4. Transform rows using the saved column order. Unseen categories produce an all-zero indicator group; they do not create new columns.
5. For Logistic Regression, fit/apply `StandardScaler` to the complete transformed matrix, including one-hot columns, then apply the estimator. Tree models use the matrix without this scaler.

The transformed dimension depends on categories present in the fit partition. Eleven source predictors do not necessarily mean eleven estimator input columns. Both source predictor order and transformed column names are recorded in metadata.

The median used for an unknown monetary value is a model preprocessing value, not an assertion that the underlying freight value is known. Database analytics preserve unknown EU amounts as `NULL`; this demo preprocessing is not permission to invent comparable EU values.

## Leakage controls and temporal evaluation

### Mechanical checks

The [leakage audit](ml/features/leakage.py) checks a consistent feature schema, the predictor allowlist, equal observation/cutoff time, and freight-feature timestamps. The typed schema requires timezone-aware timestamps, normalizes them to UTC, and rejects `freight_feature_at > feature_cutoff_at`.

These checks can reject inconsistent metadata. They cannot establish that an upstream timestamp is truthful or that an aggregated source was actually available at that time. That requires source-level evidence.

### Chronological split

The [splitter](ml/features/split.py) groups rows by hazard, sorts hazards by observation time, and allocates hazard groups chronologically without shuffle. One hazard cannot appear in multiple partitions, and adjacent time ranges must not overlap. Every partition must contain both classes. At least five distinct hazards are required by this splitter; that is an implementation minimum, not a sufficient scientific sample size.

| Partition | Dates in the fixture | Rows | Positive / negative |
|---|---|---:|---:|
| Train | Jan–Sep 2025 | 9 | 4 / 5 |
| Validation | Oct–Dec 2025 | 3 | 2 / 1 |
| Test | Jan–Mar 2026 | 3 | 1 / 2 |

The 60/20/20 allocation is by hazard groups; row proportions may differ for real datasets with multiple edges per hazard. The fixture has one row per hazard, so its row counts also follow 60/20/20.

Candidate preprocessing and estimators use Train only. Validation chooses the model family. The selected family is then refitted, including preprocessing, on Train + Validation, and Test is evaluated after that choice. Test rows do not participate in this refit.

### Remaining dependence

The label and predictors share impact-related ingredients, particularly severity and freight exposure context. Removing `target_*` columns and enforcing chronological cutoffs does not remove this structural dependence. This is a material reason that high fixture metrics cannot be treated as evidence of forecasting skill on independent real outcomes.

## Models and training

### Logistic Regression: the deployed baseline

Let $z$ be the preprocessed, standardized feature vector. The model computes:

$$
s = b + \sum_j w_j z_j,\qquad
\hat p = \sigma(s) = \frac{1}{1+\exp(-s)}.
$$

Training fits the intercept and coefficients for the proxy class using regularized logistic classification. `class_weight="balanced"` adjusts class contributions based on fit-partition frequencies. The model is a tabular edge classifier; the graph search is performed by the separate C++ router.

Configuration:

```json
{
  "C": 1.0,
  "class_weight": "balanced",
  "max_iter": 1000,
  "solver": "liblinear",
  "random_state": 42
}
```

The active implementation uses scikit-learn's default L2 regularization for this configuration. `C` is the inverse regularization-strength parameter; see the [estimator documentation](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html). Coefficient signs and magnitudes describe the fitted transformed model; they are not causal estimates of the effects of changing a road or hazard.

### Random Forest

Averaged tree classification is implemented using `RandomForestClassifier` with **300 estimators**, `min_samples_leaf=2`, `class_weight="balanced_subsample"`, `n_jobs=1`, and `random_state=42`. It can capture nonlinear feature relationships, but this experiment does not show that additional flexibility improves generalization.

### XGBoost

`XGBClassifier` uses `objective="binary:logistic"`, `eval_metric="logloss"`, **300 estimators**, `max_depth=4`, `learning_rate=0.05`, `subsample=0.8`, `colsample_bytree=0.8`, `n_jobs=1`, and `random_state=42`. These parameters are fixed in the [versioned configuration](ml/configs/week-6-7-v1.json); the reported comparison is not a hyperparameter-search result.

### Selection procedure

For `compare`:

1. Fit each configured candidate and its preprocessing on Train.
2. Compute validation AP, Brier score, and ROC AUC.
3. Rank by AP descending, then Brier ascending, then fixed order: Logistic Regression → Random Forest → XGBoost.
4. Fit the selected family afresh on Train + Validation.
5. Compute the selected model's Test metrics and save its artifact/report.

ROC AUC is reported but is not a selection criterion. `train` uses this same evaluation/refit procedure with Logistic Regression as its only candidate. Neither demo command adds Platt calibration or selects a binary decision threshold.

## Evaluation results

### Validation comparison

This table records the Linux reproduction; environment details follow.

| Candidate | AP ↑ | Brier score ↓ | ROC AUC ↑ |
|---|---:|---:|---:|
| **Logistic Regression** | **1.000000** | **0.002498** | **1.000000** |
| Random Forest | 1.000000 | 0.007770 | 1.000000 |
| XGBoost | 0.666667 | 0.271600 | 0.500000 |

Logistic Regression won because its Brier score was lower than Random Forest's after their AP tie. XGBoost was lower in the primary ranking metric on these three validation examples. This is an observation about the fixed fixture/configuration, not an intrinsic ordering of the model families.

### Selected model on held-out Test

| Metric | Value | Evaluation sample |
|---|---:|---|
| Average Precision | 1.000000 | 3 observations: 1 positive / 2 negative |
| ROC AUC | 1.000000 | The same 3 observations |
| Brier score | 0.0004121293869183399 | The same 3 observations |

Validation metrics describe candidates fitted on 9 rows; the Test metrics describe the selected model refitted on 12 rows. A lower Test Brier score than Validation Brier score does not by itself diagnose overfitting or prove better generalization.

Only the selected model's Test metrics are used here. The Test set is not used to select among the three candidates. The demo report does not publish an optimized-threshold confusion matrix, confidence intervals, cross-validation means, or a real-world model comparison.

### Metric interpretation

**Average Precision** summarizes the precision–recall ranking. In scikit-learn it weights precision by recall increments; it should not be casually described as the trapezoidal area under the PR curve. On a Test set with one positive example, AP = 1 means that this positive example was ranked ahead of the negatives, not that every operating threshold is perfect. See the [AP definition](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.average_precision_score.html).

**ROC AUC** measures the ordering of positive relative to negative scores. With one positive and two negatives, there are very few such comparisons. A perfect result on this sample says little about rare failures in real operations.

**Brier score** measures probability error:

$$
\operatorname{Brier}=\frac{1}{N}\sum_{i=1}^{N}(\hat p_i-y_i)^2.
$$

A lower value means predictions were closer to these labels. It does not replace reliability analysis, adequate sample size, or assessment under distribution shift. These three metrics answer different questions; AP = 1 is not an accuracy percentage. The [calibration guide](https://scikit-learn.org/stable/modules/calibration.html) explains why Brier score alone does not isolate calibration quality.

### Reproduction environment

The values above were independently regenerated on **6 December 2026** using the built API image in a disposable Linux container with networking disabled: **scikit-learn 1.9.1, XGBoost 3.2.0**. Feature construction and leakage audit passed. Baseline predictions matched the deployed artifact for all 15 observations with absolute tolerance `1e-12`.

The Dockerfile installs dependencies using version ranges. `uv.lock` provides a separate locked development environment. The recorded Docker environment is evidence for this result, not a promise that an arbitrary future image build has identical dependency or serialization bytes.

A separate Windows reproduction using Python 3.11.7, NumPy 2.4.6, scikit-learn 1.9.1, and XGBoost 3.2.0 returned XGBoost validation Brier **0.27182630430935095**, compared with Linux **0.2715996652409614**. XGBoost AP/ROC AUC, the other candidates' reported metrics, the selected Logistic Regression model family, and its Test metrics matched. The Linux value was rechecked in a second offline container run. These observations establish an environment-dependent difference, not its root cause; cross-platform bitwise equality for all candidates is not claimed.

## How well does the model work?

### What the current evidence supports

- The pipeline can construct typed features and labels from a pinned source, enforce the implemented temporal/schema rules, compare candidates, and reproduce the selected result.
- The selected artifact produces finite probabilities and can be reloaded with preserved feature order and checksum checks.
- Those probabilities influence native route choice and can be explained and stored with lineage.
- Logistic Regression fits this small synthetic proxy example well under the specified split.

### What remains unestablished

- Predictive accuracy or calibration on observed shipment disruptions, delays, or losses.
- Generalization to new regions, reporting systems, event types, or future operating conditions.
- Robustness to realistic class imbalance, label noise, uncertain geometry, missing freight coverage, and deployment drift.
- A measured reduction in real losses from using the risk-aware route.

The practical assessment is therefore **a functioning and reproducible educational ML subsystem, with real-world quality still unvalidated**. The strong fixture metrics and the limited scientific claim are both part of the result.

## Calibration and the Houston pipeline

The [Houston trainer](ml/training/week12.py) is distinct from the demo baseline. It supports the same three estimator families but adds explicit export checks, a calibration partition, and thresholded evaluation.

### External export requirements

The manifest records data pack, graph version, network release, dataset SHA-256, row count, source, upstream version, retrieval timestamp, `provenance_kind="external"`, and source release IDs. Rows must match the pinned Houston graph/network, reference known directed edges, use v1 features, and pass leakage/provenance checks.

The graph snapshot time is **2026-10-12 07:58:33 UTC**. The validator rejects observations earlier than that snapshot instead of silently presenting the current graph as historical road evidence. It also checks duplicate hazard/edge observations, freight coverage, retrieval time, and listed release identities. Declaring a manifest external does not independently establish the scientific quality of its contents.

### Four chronological partitions

Hazards are sorted in time and assigned to **Train / Calibration / Validation / Test**. The implementation requires at least 12 distinct hazards and both classes in every partition. Train receives `floor(n/2)` hazard groups; Calibration and Validation each receive `max(2, floor(0.15*n))`; the remainder is Test. Row ratios need not match group ratios.

- **Train:** fit preprocessing and each base estimator.
- **Calibration:** fit a sigmoid on each estimator's raw-probability logits.
- **Validation:** compare calibrated candidates and choose a decision threshold by F1.
- **Test:** evaluate the selected calibrated model and frozen threshold.

Unlike the demo comparison, this workflow does not refit the winner on Train + Validation afterward, which would invalidate the separate calibration/threshold arrangement.

### Platt-style probability calibration

Raw probabilities are clipped to `[1e-12, 1-1e-12]`, transformed to logits, and passed to a Logistic Regression calibrator fitted on Calibration only. Calibration is versioned as `platt-logit-v1`. Conceptually:

$$
\hat p_{\mathrm{cal}} = \sigma\bigl(a\,\operatorname{logit}(\hat p_{\mathrm{raw}})+b\bigr).
$$

Implementing this transformation does not prove that the resulting probabilities are well calibrated on a new population. Independent calibration evaluation remains necessary.

### Threshold and error analysis

The threshold search considers `0`, `1`, and observed validation probabilities. It maximizes validation F1; ties choose the larger threshold. Test precision, recall, and F1 use that frozen threshold. The router still receives continuous calibrated probabilities, not thresholded classes.

Validation-only error analysis reports confusion counts, precision/recall/F1, slices by hazard type and road class, and individual errors. The test set is not used for this tuning.

The command also produces a label-free held-out feature export and records its checksum. Backend wiring requires a matching Houston artifact, calibrated model, matching held-out JSON export, and prediction registry. This runtime compatibility gate is not a substitute for independent scientific acceptance.

No numerical real-Houston performance claim is made here: the accepted external historical export and resulting real-data evaluation are not part of this demonstration. EU risk inference is explicitly unavailable.

## Artifacts, identity, and reproducibility

### Artifact contents

| File / field | Purpose |
|---|---|
| `model.joblib` | A `ModelBundle` containing the fitted preprocessing, estimator, and optional calibrator/threshold |
| `metadata.json` | Model/config/schema identities, dataset and artifact SHA-256, predictor order, transformed feature names, training cutoff, and report |
| Training report | Candidate validation metrics, selected family, Test metrics, and chronological split manifest |
| Houston additions | Calibration version, decision threshold, source-export metadata, and held-out feature-export checksum |

Loading verifies the artifact checksum, `ModelBundle` type, model/config/schema identity, source predictor order, calibration version, and threshold against metadata. It fails instead of silently rebuilding or substituting an artifact.

Joblib artifacts are trusted local binaries: loading an untrusted pickle-compatible file can execute code. A checksum detects disagreement with supplied metadata; it is not a signature authenticating an unknown producer.

### Model version versus artifact checksum

The demo model-version suffix is derived from dataset checksum, feature schema, configuration version, configured model parameters, model name, and random state. It is not a complete content hash of the fitted object or the Python environment. The serialized artifact has its own SHA-256.

| Feature JSONL byte form | Dataset SHA-256 | Demo model version |
|---|---|---|
| Linux LF | `9f02d6f7bd25c9a62b17c1cfa2e7b63603ca5017314b03d3d341841f7b4ce1ec` | `logistic_regression-risk-features-v1-dcba55ddd2bb` |
| Windows CRLF | `74f67a8f85faa5e0b3642e709b7be7db747bf64419ff1e93e23ccb48713aab72` | `logistic_regression-risk-features-v1-8a589c370f0b` |

These feature datasets have identical LF-normalized content. Reports retain the actual byte identity instead of declaring the two raw hashes equal. Pickle bytes can differ between environments even when predictions match; reproduction checks compare declared identities, reports, and probabilities under a stated tolerance.

## Online and batch inference

### Runtime flow

```mermaid
flowchart LR
    C["Hazard / pack / impact context"] --> V["Validate graph and model identity"]
    V --> F["Load compatible features"]
    F --> P["Saved preprocessing + estimator"]
    P --> O["Finite edge probabilities"]
    O --> R["Registry / explanations"]
    O --> G["Native routing overlay"]
```

The artifact is loaded during service initialization. No request trains a model. Features come from a configured repository; clients cannot provide arbitrary model paths, predictors, or probabilities to the prediction endpoint.

The default integrated Compose environment uses `RISK_ARTIFACT_DIR=/app/model-artifacts/synthetic-dev-mini` and `RISK_FEATURE_SOURCE=postgres`. The PostgreSQL adapter supports approved `dev-mini` graph, impact, assignment, freight-release, and period identities. Reads use one repeatable-read, read-only snapshot for a feature calculation.

### Configuration boundaries

| Setting | Meaning |
|---|---|
| `RISK_ARTIFACT_DIR` | Direct trusted artifact directory; takes precedence over root/version resolution |
| `MODEL_ROOT` + `RISK_MODEL_VERSION` | Alternative artifact location; a configured version must match metadata |
| `RISK_FEATURE_SOURCE` | `json` or `postgres` |
| `RISK_FEATURES_PATH` | Versioned JSON feature envelope when using the JSON repository |
| `RISK_PREDICTION_STORE` | `postgres` or `off`; defaults to PostgreSQL for PostgreSQL features, otherwise off |
| `DATABASE_URL` | Required for PostgreSQL features or prediction persistence |

An invalid combination yields an unavailable service; it does not enable another territory's model as a fallback.

### API example

`POST /api/v1/risk/predict`:

```json
{
  "data_pack": "dev-mini",
  "hazard_id": "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
  "impact_version": "intersects-v1"
}
```

An optional exact `model_version` can pin the active artifact. The API obtains the graph version from the loaded pack. Results include model/schema/graph/impact identity, a prediction timestamp, and directed edge IDs as decimal strings with probabilities. String IDs preserve signed-int64 identity across the JavaScript boundary.

| Condition | Prediction API behavior |
|---|---|
| Valid completed calculation | HTTP 200 with edge predictions |
| Completed calculation with no impacted edges | HTTP 200 with an explicitly valid empty list |
| Unknown pack or hazard | HTTP 404 |
| Conflicting requested/model/feature context | HTTP 409 |
| Invalid request shape | HTTP 422 |
| Missing/incomplete features, artifact or dependency failure; unsupported EU model | HTTP 503 |

### Batch behavior and persistence

`predict_many` validates all contexts and combines their feature rows into one model call, then partitions outputs back into hazard batches. Duplicate contexts and invalid probability counts are rejected. Validation and inference complete before registry writes; persistence remains transactional per hazard batch, not atomic across the entire multi-hazard request.

When enabled, PostgreSQL records models, model runs, prediction batches, edge probabilities, source/cutoff lineage, and feature contributions. Existing captured identities are checked for consistency rather than overwritten with conflicting values.

The batch fingerprint hashes canonical JSON including context, edge predictions sorted by numeric ID, **and `predicted_at`**. A new prediction at another timestamp may have a different fingerprint despite equal probabilities. It identifies a captured batch, not a universal cache key for an input context.

## Explaining a prediction

### Supported explanation methods

| Model | Implementation / method label | Output scale |
|---|---|---|
| Logistic Regression | Standardized feature × coefficient, intercept as base; labeled `linear-shap` by the API | Uncalibrated log-odds |
| XGBoost | Native `pred_contribs=True` / Tree SHAP | Uncalibrated raw margin |
| Random Forest | [`shap.TreeExplainer`](https://shap.readthedocs.io/en/latest/generated/shap.TreeExplainer.html) / Tree SHAP | Uncalibrated positive-class probability |

For Logistic Regression, the implementation gives the exact additive decomposition of the fitted logit:

$$
s = b + \sum_j w_j z_j.
$$

A positive contribution increases the model logit; a negative contribution decreases it. These contributions do not add directly to a probability. The method label does not imply a separately estimated causal attribution or a background-distribution SHAP study.

### Stored explanations

`GET /api/v1/risk/explanations/{batch_fingerprint}/{edge_id}` reads a captured prediction; it does not rerun inference. The registry stores all feature contributions. The response exposes the five largest absolute contributions, their feature values, the base value, method, and output scale, together with the prediction lineage.

The displayed top five may not reconstruct the full score because other contributions are omitted. For a calibrated model, feature contributions describe the underlying uncalibrated output; calibration is a separate transformation. Manual overrides and closures are also separate from model explanations.

Malformed IDs/fingerprints return 422, missing captured records return 404, and unavailable persistence returns 503. The explanation contract is [documented separately](contracts/risk-explanations-v1.md).

## From predictions to routes

The model evaluates edges; C++ chooses the path. For a permitted edge, the effective risk precedence is **manual override → model probability → graph base risk**. A blocked edge is excluded first. Missing model coverage does not establish safety or a zero-risk estimate.

The risk-aware objective is:

$$
J(P)=\sum_{e\in P} d_e\,(1+\lambda r_e),\qquad \lambda\geq0.
$$

The router minimizes this objective without thresholding model probabilities. A larger risk weight can favor a longer path. A zero weight recovers the physical-distance objective. Physical route distance remains separate from objective cost.

The reported aggregate risk is:

$$
\bar r(P)=\frac{\sum_{e\in P}d_e r_e}{\sum_{e\in P}d_e},
\qquad r_{\max}(P)=\max_{e\in P}r_e.
$$

Neither aggregate is the probability of route failure. The implementation does not estimate dependence between edge outcomes or compound them into a trip-level event probability.

For the default synthetic example `1 → 6`, `λ=2`:

| Route | Distance | Weighted risk | Maximum edge risk |
|---|---:|---:|---:|
| Shortest | 3,000 m | ≈ 0.72 | ≈ 0.87 |
| Risk-aware | 3,600 m | ≈ 0.18 | ≈ 0.20 |

The 20% distance increase and lower score demonstrate the cost trade-off. They do not measure avoided delay, prevented accidents, or economic benefit. Router benchmarks in the project measure graph search, not model training or inference latency.

## Reproduce the experiment

### Run the integrated application

Use the [one-command quick start](README.md#quick-start). The Docker build generates the trusted demo artifact from the committed fixture. The `basic` mode is sufficient for synthetic ML and does not require the private EU source archive.

### Reproduce training with the locked development environment

Prerequisites: Git, uv, and Python 3.11–3.13. Run from the repository root. These commands do not require PostGIS or the native router:

```sh
uv sync --frozen --extra ml --extra test
uv run --frozen --no-sync python -m ml.cli build-features --input data/sample/dev-mini/ml/historical-source-v1.jsonl --output data/processed/ml-reproduction/features.jsonl
uv run --frozen --no-sync python -m ml.cli audit-leakage --dataset data/processed/ml-reproduction/features.jsonl --report data/processed/ml-reproduction/leakage.json
uv run --frozen --no-sync python -m ml.cli train --dataset data/processed/ml-reproduction/features.jsonl --artifact-dir ml/artifacts/ml-reproduction/baseline --report data/processed/ml-reproduction/baseline.json
uv run --frozen --no-sync python -m ml.cli compare --dataset data/processed/ml-reproduction/features.jsonl --artifact-dir ml/artifacts/ml-reproduction/selected --report data/processed/ml-reproduction/comparison.json
```

Run the commands in order and stop on failure. Expected controls are 15 feature rows, a successful leakage report, a 9/3/3 split, Logistic Regression as the comparison winner, and the selected baseline metrics above within the reported precision. Record every candidate's actual values and environment; the observed Windows/Linux XGBoost difference is documented above. Inspect the JSON reports, not just the command exit status. Outputs and model binaries are ignored by Git.

### Verify independent baseline runs

```sh
uv run --frozen --no-sync python -m scripts.verify_week16_backend --output data/processed/ml-reproduction/independent.json
```

This existing verifier builds and trains in separate subprocesses, reloads both artifacts, checks pinned feature identities and split sizes, and compares all 15 probabilities with absolute tolerance `1e-12`. It records the actual Git commit, checkout changes, platform, dependency versions, and both artifact hashes. It verifies the baseline, not the three-candidate experiment. The optional EU archive check is unrelated to model quality.

### Train a Houston candidate only with a real export

The following paths are inputs the data owner must supply; they are not bundled real-data results:

```sh
uv run --frozen --no-sync python -m ml.cli week12-final --dataset data/processed/houston-history.jsonl --manifest data/processed/houston-manifest.json --artifact-dir ml/artifacts/houston-candidate --features-output data/processed/houston-heldout.json --report data/processed/houston-training.json
```

The external export must satisfy the [export requirements](#external-export-requirements) and the [executable validator](ml/training/week12.py). Do not use the synthetic fixture to claim real-Houston acceptance or change checksums to make an incompatible export pass.

## Testing and failure diagnosis

### Relevant regression checks

```sh
uv run --frozen --no-sync python -m pytest ml/tests/test_features.py ml/tests/test_training.py ml/tests/test_inference.py ml/tests/test_week12.py ml/tests/test_week13_batch.py ml/tests/test_week13_errors.py -q
```

These exercise feature and target validation, temporal splitting, preprocessing, deterministic selection, artifact rejection/round trips, inference context checks, calibration/threshold logic, explanation reconstruction, batch behavior, and validation-only error analysis. Database integration tests require a separately migrated disposable PostgreSQL/PostGIS environment; a unit run is not proof of those persistence paths.

### Failure interpretation

| Symptom | Inspect first |
|---|---|
| Feature build or leakage audit rejects rows | Target consistency, duplicated contexts, schema version, observation/cutoff time, and freight timestamp |
| Split cannot be built | Distinct hazard count, chronological boundaries, and both classes in every partition |
| All values missing for a predictor | Training-source coverage; median imputation needs at least one observed training value |
| Artifact fails to load | Trusted path, checksum, metadata/model/config/schema agreement, dependency compatibility, and predictor order |
| Known hazard returns 503 | Calculation state, feature availability, model initialization, DB connection, and requested data-pack support |
| Prediction context returns 409 | Requested model, graph/network, feature schema, hazard, and impact identity |
| Explanation absent | Registry setting, captured batch fingerprint, edge identity, persistence, and method dependencies |
| EU routing works but ML does not | Expected capability separation: a routable graph does not supply a validated ML model |

Fix the source/configuration problem and rerun the relevant stage. Missing data should not be converted to negative examples, zero risk, or successful empty calculations.

## Requirements for real-world validation

A credible external evaluation needs:

1. **A defensible outcome:** independent observations of the operational quantity to be predicted, or an explicitly justified proxy with sensitivity analysis.
2. **Representative data:** sufficient hazards, road types, regions, periods, and rare positive cases, with source coverage and exclusions documented.
3. **Historical availability evidence:** predictors known before the event; annual statistics and current road snapshots cannot automatically stand in for historical state.
4. **Appropriate splits:** keep correlated events/groups together, separate time periods, and assess geographic transfer with independently held-out data.
5. **Strong comparisons:** simple rules, constant/base-rate references, and alternative models evaluated under the same protocol; tune without using Test.
6. **Uncertainty and calibration:** suitable intervals or resampling, reliability analysis, and operating-threshold evaluation aligned with false-positive/false-negative costs.
7. **Error analysis:** investigate hazard/road/coverage slices, label noise, missingness, and failure cases rather than only a global metric.
8. **Operational evidence:** measure feature/inference latency, resource requirements, routing effects, and downstream outcomes separately; preserve reproducibility and monitor drift.

These are validation requirements, not completed experimental claims. The current subsystem supplies a tested implementation on which that work can be built.

## Code and reference documents

| Area | Source |
|---|---|
| Target and typed rows | [schema.py](ml/features/schema.py) · [target definition](docs/ml/target-definition.md) |
| Feature construction / I/O | [builder.py](ml/features/builder.py) · [io.py](ml/features/io.py) |
| Leakage / split | [leakage.py](ml/features/leakage.py) · [split.py](ml/features/split.py) |
| Preprocessing / training / artifacts | [pipeline.py](ml/training/pipeline.py) · [configuration](ml/configs/week-6-7-v1.json) |
| Houston calibration / evaluation | [week12.py](ml/training/week12.py) · [error analysis](ml/evaluation/week13.py) |
| Service / repositories | [service.py](ml/inference/service.py) · [PostgreSQL features](ml/inference/postgres.py) · [backend wiring](backend/app/risk.py) |
| Explanations / captured batches | [explanations.py](ml/inference/explanations.py) · [store.py](ml/inference/store.py) · [identity.py](ml/inference/identity.py) |
| CLI / reproduction | [cli.py](ml/cli.py) · [independent verifier](scripts/verify_week16_backend.py) |
| Routing / diagnostics | [algorithms](docs/routing/algorithms.md) · [risk overlay](contracts/risk-overlay-v1.md) · [diagnostics contract](contracts/route-risk-diagnostics-v1.md) |
| Scientific scope | [Model card](docs/ml/model-card-dev-mini.md) · [EU feature-compatibility audit](docs/ml/week-10-eu-compatibility.md) |

Historical notes may describe integration gates that have since changed. For current behavior, use the source and contracts linked above; for scientific claims, preserve the experiment's actual data, environment, and evidence.

---

[↑ Back to top](#machine-learning-in-freight-disruption-radar) · [Project overview](README.md) · [Обзор на русском](README-ru.md)
