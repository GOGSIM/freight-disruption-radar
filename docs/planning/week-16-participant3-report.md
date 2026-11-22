# W16 participant 3 — Backend/ML freeze and RC preparation

Issue: [#65](https://github.com/GOGSIM/freight-disruption-radar/issues/65).
Branch: `codex/week16-participant3-release`, based on accepted main
`3cafb9ea021b23abe7151f97e00616728fcd698e` (#61).

## Delivered

- Canonical Git Backend/ETL/ML inventory and read-only checker with staged,
  untracked, deleted and working-tree drift rejection.
- Independent-process synthetic model reproduction with pinned dataset/model,
  leakage audit, split and probability checks; candidate/environment evidence.
- Dedicated locked-environment CI for freeze, OpenAPI and model reproduction.
- W15 CI failure diagnostics preserved before cleanup.
- Bootstrap options for isolated projects/separate reports, stale-success removal,
  and immutable saved-result reread checks.
- [Freeze policy](../release/backend-freeze.md), [release checklist](../release/week16-checklist.md)
  and [RC release notes draft](../release/v1.0.0-rc1.md).

## Validation

Validation results and candidate SHAs are recorded below after execution.
Reports, original data, model artifacts, build output and DB dumps stay outside Git.

## Outstanding shared gates

At initial implementation, #63 is draft at
`874140e002b08a292cef9d7213a18105b0489cdb`. #61 is already merged; #63 still
declares it pending in its inventory. Participant 2 must reconcile that inventory
with accepted main before final sign-off. No routing/native/benchmark input or
contract change is included in this participant 3 work.

Participant 1 DB sign-off, #63 acceptance, exact-final-main CI, protected backup,
restore and second-person/manual acceptance remain explicit release gates.
No release tag or prerelease may be claimed until those conditions are evidenced.
