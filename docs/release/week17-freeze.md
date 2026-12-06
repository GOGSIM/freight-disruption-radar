# Source integrity and reproducibility

## Active verification inputs

| Component | Inventory |
|---|---|
| Backend / ETL / ML | [backend-freeze-w17.json](backend-freeze-w17.json) |
| Router / shared frontend | [router-freeze-w17.json](../routing/router-freeze-w17.json) |

The executable scope policy is
[`SCOPES`](../../scripts/verify_w17_freeze.py) in the verifier.
It includes implementation, tests, contracts, pinned data, database definitions,
build/runtime configuration, scripts, dependency locks, and CI. The router
projection additionally includes C++ and frontend files.

Each inventory records a complete committed source candidate, its accepted-main
identity, pending integrations, file blob IDs, canonical-byte hashes, sizes,
and a component fingerprint. A successful check establishes byte integrity,
not scientific ML validity, deployment approval, or a release tag.

## Check the working tree

Run from the repository root:

```sh
python -m scripts.verify_w17_freeze --component backend --check docs/release/backend-freeze-w17.json --require-integrated
python -m scripts.verify_w17_freeze --component router --check docs/routing/router-freeze-w17.json --require-integrated
```

Files inside a scope must match one complete candidate; mixing files from
different candidates is rejected. Canonical Git bytes handle normal LF/CRLF
checkout conversion. Generated model binaries have separate artifact checksums.

Documentation under scoped paths is also an input. An intentional documentation
deletion therefore requires a new capture even when application code is unchanged.
Do not narrow the scope or disable the verifier to accommodate cleanup.

## Capture an intentional change

Commit and review the source change first. Then capture each affected component
using the actual accepted-main SHA and a new candidate identifier:

```text
python -m scripts.verify_w17_freeze --component backend --capture docs/release/backend-freeze-w17.json --candidate-id NAME --accepted-main FULL_MAIN_SHA
python -m scripts.verify_w17_freeze --component router --capture docs/routing/router-freeze-w17.json --candidate-id NAME --accepted-main FULL_MAIN_SHA
```

For an actual unmerged dependency, add `--pending-pr NUMBER:FULL_HEAD_SHA`.
Empty pending integrations must reflect the real integration state. Save the
inventory in a subsequent commit so the capture does not refer to itself.

Older source states remain recoverable in Git. Historical W16 inventories and
their checkers retain their original format and evidence; active CI verifies
the W17 inventories against the current candidate.

## Export for a routing rehearsal

```sh
python -m scripts.verify_w17_freeze --component router --check docs/routing/router-freeze-w17.json --export-selected /tmp/w17-router-freeze.json
```

The routing driver accepts this selected record, not an entire candidate set.
Run write/restore rehearsals only against a disposable test stack; see the
[routing rehearsal guide](../routing/release-rehearsal.md).
