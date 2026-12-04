# W17 integrated main integrity

## Current state, 4 December 2026

The dependent MRs have been merged into main, in order:

- #68: `a24fa79de5eb04b957966143cfc23ac42e5404c9`;
- #69: `235bc22a858d68ed18f6f0c7e4466a94f5d27121`;
- #71: `fdd7752d5781a6971ecf2200840a821b1de16938`.

Each active W17 inventory now contains one complete `main-w17-20261204`
candidate captured from that final committed main. Its source/tree and accepted
main are recorded in the JSON. Pending integrations are empty because all three
MRs are actually merged, not because a check was bypassed. The inventory-only
follow-up does not change the scoped source. Intermediate W17 records remain
historical in Git; historical W16 inventories and checkers are unchanged.

Both ordinary integrity checks and their integration guards must pass:

```text
python -m scripts.verify_w17_freeze --component backend --check docs/release/backend-freeze-w17.json --require-integrated
python -m scripts.verify_w17_freeze --component router --check docs/routing/router-freeze-w17.json --require-integrated
```

The component scope, atomic matching and selected-router rehearsal format are
unchanged. A new scoped change requires a new reviewed committed-source capture.
Merged dependencies and source integrity are not deployment approval or a claim
of scientific ML validation, public Photon availability or visual equivalence to
external reference images. README preparation is a separate task.

## Historical pre-merge policy and captures

The sections below preserve the capture protocol and dated pre-merge decisions.
Descriptions of pending MRs or multiple active records refer to their historical
states and are superseded by the current-state section above.

These inventories describe W17 candidate source integrity. They do not declare
participant 2/3 joint acceptance, merged dependencies, scientific ML validation,
visual acceptance, release or deployment approval. The W16 inventories and their
checkers remain unchanged historical evidence.

## Scope and ownership

The executable policy is `SCOPES` in `scripts/verify_w17_freeze.py`.
Participant 3 prepares the backend/ML candidate and shared CI configuration;
participant 2 reviews the router/UI scope and the combined source. This document
records a proposed, executable W17 policy; another owner's acceptance must be
recorded explicitly in review rather than inferred from a green integrity check.

Both components include backend/tests, contracts, pinned packs/sample inputs,
database SQL/fixtures, ETL, ML, migrations, runtime/build settings (including
`.dockerignore`, which controls both Docker build contexts) and locks,
all driver/restore/checker scripts, nginx and workflows. Backend additionally
pins the shared API-base normalizer. Router additionally pins C++/pybind and the
entire frontend source, scripts, tests and dependency locks. This includes the
new endpoint policies/preconditions, immutable road proofs, map/analytics modules
and actual scenario consumers omitted by the historical W16 router scope.

Generated outputs, personal configuration and the inventories themselves are not
source inputs. Git canonical bytes preserve LF/CRLF equivalence. Added/deleted
files, symlinks, staged changes and modified working files are rejected. Reading
the index alone is insufficient, including when a staged edit is hidden by a
restored working file.

## Explicit stacked candidates

W17 is published as three dependent MRs. Initial complete manifests cover
participant 3, participant 3 + participant 1, and all three participants.
Additional whole manifests record reviewed changes to the combined candidate.
Each manifest has its actual committed source/tree, accepted
main, explicit pending PR/source refs and full per-file identities. Exact refs
are recorded in the JSON rather than copied into a second editable table here.

A check must match exactly one **whole** candidate. It cannot pick an acceptable
hash separately for each file or combine files from different candidates. Any
change outside these explicitly captured states requires reviewed source and a
new candidate capture. Earlier states support intermediate PR/merge checks;
their acceptance is not permission to deploy an incomplete W17 product.

The previous-scope router set additionally contained `p2-review-20261202`, captured from source
`8dd2eb283609573293bbfffbc493e354d985df86` after the map-picking and explicit
road-reload fixes. Its only differences from the earlier `joint` record are the
three unified UI modules and two related frontend test files. At that point the
three previous whole records and the backend set were unchanged. Participant 2's
review of that earlier scope and its exact local evidence
are recorded in [the 2 December report](../planning/week-17-review-2026-12-02.md);
this does not declare participant 3's acceptance of the new UI source.

The subsequent previous-scope `p2-draft-retry-20261202` record captured source
`28bb4510af20e00aee45fc19873b142a6ea4b791`: preserving editable drafts across
failed explicit reloads. Relative to `p2-review-20261202`, only controller/draft
storage and their two frontend test files changed. That capture left the four
earlier whole records and both then-current scope policies unchanged.
See [the focused draft report](../planning/week-17-draft-retry-2026-12-02.md).

Pending lists intentionally remain populated while the MRs are unmerged.
`--require-integrated` still rejects them. After integration/review, retire the
intermediate candidates and explicitly capture the final main with truthful refs;
never clear pending just to obtain a green release gate.

```text
python -m scripts.verify_w17_freeze --component backend --check docs/release/backend-freeze-w17.json
python -m scripts.verify_w17_freeze --component router --check docs/routing/router-freeze-w17.json
```

Capture accepts only committed source. `--capture` creates a one-candidate set;
assemble complete candidate records without altering them, using `bundle()`.
The capture protocol is:

```text
python -m scripts.verify_w17_freeze --component router --capture OUTPUT.json --candidate-id NAME --accepted-main FULL_MAIN_SHA --pending-pr NUMBER:FULL_SOURCE_SHA
```

Repeat `--pending-pr` for each actual dependency. The source commit precedes the
inventory-only commit to avoid self-reference. Changes to frozen scripts/tests,
CI, settings or runtime require a new capture, not a workflow-side auto-refresh.

## Rehearsal export and CI

The active bootstrap/backend/routing jobs check the W17 sets. The routing job
exports only the matching, verified router record for the API-side rehearsal:

```text
python -m scripts.verify_w17_freeze --component router --check docs/routing/router-freeze-w17.json --export-selected /tmp/w17-router-freeze.json
```

The API driver accepts this selected W17 router record and the historical W16
router format. It rejects a whole set or a backend record before any publication.
Distance, geometry, identity, bbox/limit/version and immutable-read assertions are
unchanged. No Git/frontend checkout inside the API image is needed to select a
record: the host-side integrity check performs selection before export/copy.

The same scripts still reproduce/check W16 using their historical inputs. Active
W17 CI does not compare intentionally changed runtime with those old bytes.

## Docker build-context scope update, 3 December 2026

Both scopes now include `.dockerignore`: excluding a required input changes the
Docker build even when that input's source bytes are unchanged. The active sets
are recaptured as three complete states using the exact main and participant
refs recorded in each candidate. The current joint state includes the latest
participant 1/2 changes at those refs; their acceptance is not inferred.

Earlier W17 records, including the additional participant 2 UI records described
in downstream reports, used the previous scope. They remain historical in Git;
they must not be copied into the expanded-scope sets. Those reports describe
their original candidates, not the current manifests. W16 historical artifacts
and checkers are unchanged. Pending integration and final-main review rules above
remain in effect.

Participant 2 has integrated the expanded-scope sets from #68 `d8d49b3` and the
map changes from #69 `891f771` into `7bdc944`. Both actual component projections
match the new `joint` records exactly (router 598 files / backend 435 files).
The two active JSON files are identical to #68's reviewed sets; no previous-scope
UI record was reintroduced and no fresh capture was needed. See the
[3 December integration review](../planning/week-17-integration-2026-12-03.md).

## Pending draft recovery candidate, 4 December 2026

After the failed territory-reentry fix, the router set additionally contains
the whole `p2-pending-recovery-20261204` candidate captured from committed source
`01caec4b758f6f77f0dd07328881eadcf60bf576`. It uses the same expanded scope,
including `.dockerignore`:598 files. Only the unified controller and its unified
test file differ from the expanded-scope `joint` record. The original three
expanded-scope records remain byte-for-byte unchanged; no previous-scope record
was reintroduced. The router set now has four records; backend still has the
original three and selects `joint` (435 files). Pending integration guards remain.

The three-state and identical-to-#68 descriptions in the dated 3 December
section record that earlier integration. The current router change has its own
source and [focused evidence](../planning/week-17-pending-recovery-2026-12-04.md);
it does not imply the backend owner's acceptance or final release approval.
