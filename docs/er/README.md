# Database structure

Use the installed-schema documentation:

- [ER diagram](week-15.md), generated from foreign keys in the migrated database.
- [Mermaid source](er-week-15.mmd).
- [Data dictionary](../../database/docs/week-15-data-dictionary.md), including
  SQL types, constraints, indexes, triggers, and functions.
- [Machine-readable catalog](../../database/docs/week-15-schema.json).
- [Database guide](../../database/docs/week-15-database.md).
- [Migration chain](../../migrations/versions/).

The schema uses `meta` for source/release provenance, `core` for normalized
domain data, `analytics` for spatial calculations and route assignments,
and `ml` for model/prediction lineage.

The diagram records actual foreign keys, including composite keys. It does not
invent relationships from JSON fields or logical joins. Materialized-view SQL
and non-FK dependencies are described in the dictionary.

To regenerate documentation, use
[`scripts.export_db_docs`](../../scripts/export_db_docs.py) against a clean,
migrated test database. Review generated changes together with migrations.
Keep the existing catalog/ER paths: the documentation verifier and encoding
regressions use them.
