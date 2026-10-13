# W6: reusable affected-road calculation (reference)

`database/queries/affected_roads.sql` defines `analytics.affected_roads` for review
and later installation through participant #3's Alembic migration. The local
learning installer is `w6_install_calculation.sql`, restricted to `freight_w6`.

Inputs: event ID, network release ID, graph version, method (`intersects` or
`dwithin`), radius in metres (zero for intersects). Output: each matching directed
edge once, source record ID, full edge length, and nearest event-geometry distance.
The function reads road/event tables and does not persist impacts.

The event is explicitly selected, with all its stored geometries. This is spatial
exposure only: no time-window selection, road closure inference or freight loss
estimate is performed. Callers must choose temporally compatible event/network
releases. Radius calculations use geography. Missing event geometry raises an
error rather than reporting zero exposure. An unknown/empty node snapshot also
raises an error. A valid node snapshot without edges returns an empty result.

The learning installer prints aggregates for intersections and a 1200 m radius.
Expected with the unmodified synthetic fixture: 1 and 2 directed edges respectively.
Multiple geometries do not duplicate edges. Length is the full directed-edge length,
not clipped overlap length or deduplicated physical-road length.

Status updated 2026-10-13: user execution screenshots confirm 1 intersecting edge
(1113.19 m), 2 edges within 1200 m (2226.39 m), persistence for both versions,
and both modes displayed by the local panel. This is not a completed team W6.
`w6_save_both_methods.sql` adds the method-version registry and composite FK,
then replaces the original intersects-only constraint in the learning DB.
`scripts/serve_w6_panel.py` exposes a read-only local adapter on 127.0.0.1:8766;
it is specific to this fixture and is not the team's production API.
`database/tests/check_w6_saved.sql` checks saved edge IDs, counts, method settings,
and lengths against the calculation in a read-only transaction. This new check
has not yet been executed. It does not test duplicate geometries, concurrent
recalculation or migration lifecycle.
Remaining: portable reference schema/migration, broader regression tests,
API contract/integration, integration into the main frontend build, and real data.
