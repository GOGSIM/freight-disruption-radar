# W16 Backend / ETL / ML component freeze

Owner: participant 3 (`GOGSIM`). Target: **v1.0.0-rc1**, a prerelease.
This component inventory is not permission to tag or a statement of joint acceptance.

## Accepted behavior

- FastAPI `/api/v1`, OpenAPI `1.0.0`; no new endpoints or response schemas.
- Alembic head `202611160001`; no W16 migration or production index change.
- PostgreSQL-backed features and immutable scenarios/results; unavailable dependencies
  produce explicit errors rather than substituting fixtures.
- Synthetic dev-mini only: 15 observations, grouped temporal split 9/3/3,
  `risk-features-v1`, `week-6-7-v1`, logistic regression baseline.
- Linux LF feature dataset SHA-256
  `9f02d6f7bd25c9a62b17c1cfa2e7b63603ca5017314b03d3d341841f7b4ce1ec`,
  model `logistic_regression-risk-features-v1-dcba55ddd2bb`.
  Existing Windows CRLF serialization has SHA-256
  `74f67a8f85faa5e0b3642e709b7be7db747bf64419ff1e93e23ccb48713aab72`,
  model `logistic_regression-risk-features-v1-8a589c370f0b`.
  Canonical LF bytes must match; only these two raw-byte identities are accepted.
  The existing feature writer/model identity policy is unchanged.
- Original GISCO/Eurostat/GDACS ZIP: 2,051,487 bytes, SHA-256
  `6b8da34385e84571c8edf83710b407e918ec47b6629cd2795cf6dffcf713a9b4`.
  Eurostat represents BE-reported NL→DE cross-trade, not all corridor traffic.
- Houston supports its pinned road control. Real Houston ML scientific acceptance
  and EU ML remain outside this RC; EU risk inference stays HTTP 503.

## Inventory and reproduction

After integrating main `75ccb6c2557b0f7cd1c84f78ff4a280d3a38ffbc` (#63/#64),
the Backend/ML inventory is recaptured against that accepted main. Its frozen
runtime bytes are unchanged; the inventory now includes 164 files, adding the
inherited `etl/tests/test_week16_freeze.py` regression. Those merged PRs no longer appear as pending;
this does not grant release approval or participant 2 sign-off on the overlapping
lock/Compose fixes. The router inventory records #66 as its remaining dependency.

`backend-freeze.json` contains the committed source/tree, accepted main, pending
integration identities and canonical Git SHA-256/blob/size for every scoped file.
The policy is `SCOPES` in `scripts/verify_backend_freeze.py`. It covers backend,
ETL, ML, migrations, contracts, dev-mini inputs, bootstrap scripts, API image,
Compose and Python locks. Runtime files must be committed before capture.
LF/CRLF checkout conversion is normalized using Git; generated model binaries
are identified separately and are never committed. Documentation and workflow
changes require review but do not rewrite historical model/benchmark evidence.

```text
python -m scripts.verify_backend_freeze --check docs/release/backend-freeze.json
uv run --frozen python -m scripts.verify_week16_backend
```

The second command builds features and trains twice in separate processes, reloads
the trusted artifacts, audits leakage, verifies pinned identities and 9/3/3 split,
and compares all 15 probabilities with absolute tolerance 1e-12. Reports record
environment/dependency versions and both artifact hashes. Pickle byte equality
across environments is not a scientific reproducibility requirement. Optionally
pass `--archive data/processed/w15-eu-sources.zip` to validate the original ZIP too.
Output is ignored `data/processed/week16-backend.json`; dirty checkouts are marked.

W16 found and fixes a startup exception: the old lock selected llvmlite 0.36.0,
which refuses Python 3.11. An explicit `numba>=0.61` ML requirement lets the lock
resolve to Numba 0.68.1 / llvmlite 0.50.0; NumPy and scikit-learn stay unchanged.
The full `uv sync --frozen --all-extras` now installs in the isolated Windows
Python 3.11 environment. CI installs all extras, then uses `uv run --frozen --no-sync`.
This lock delta requires participant 2 review and router inventory reconciliation
before integration. Historical benchmarks keep their original environment/SHA.
Docker retains its existing pip installation path.

The clean Docker rehearsal also reproduced premature DB readiness: `pg_isready`
over the temporary initialization Unix socket passed before the final TCP server
started, so Alembic received connection refused. W16 changes the Compose DB probe
to `-h 127.0.0.1`. The new real-PostGIS startup regression delays initialization,
proves Unix readiness while the production healthcheck rejects the temporary
server, then waits for final healthy TCP startup. It rejects the old probe.
Run `python -m scripts.verify_postgres_startup`; its disposable container has no
published ports and is removed after evidence/log capture. Compose is an overlapping
router freeze input and requires participant 2 review alongside the lock change.

After dependencies are accepted, review the actual integration delta, rerun affected
checks and recapture from committed runtime using the current full main SHA:

```text
python -m scripts.verify_backend_freeze --capture docs/release/backend-freeze.json --accepted-main FULL_MAIN_SHA
python -m scripts.verify_backend_freeze --check docs/release/backend-freeze.json --require-integrated
```

Use `--pending-pr NUMBER:FULL_HEAD_SHA` for each outstanding integration.
An empty pending list is a reviewed declaration, not an automatic GitHub merge
check. Both component inventories and external PR status must agree before tag.

## Freeze exceptions

Only reproduced startup/correctness defects justify runtime changes. Add a
regression, get owner review, rerun affected checks and recapture the inventory.
Changes overlapping the router inventory require participant 2 review and may
invalidate its measurements. Never remove pending dependencies to bypass a gate.
See [release checklist](week16-checklist.md) for shared acceptance and publication.
