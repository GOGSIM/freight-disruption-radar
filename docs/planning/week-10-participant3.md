# Week 10 — participant №3 international POC handoff

Tracking: [issue #29](https://github.com/GOGSIM/freight-disruption-radar/issues/29).

## Fixed source snapshot (4 November 2026 UTC)

The real data pack is `eu-nl-de-be-2024`. Eurostat `road_go_cta_gtt` selection is
`freq=A`, `unit=THS_T`, `tra_type=TOTAL`, `c_load=NL`, `c_unload=DE`,
`geo=BE`, `time=2024`, `nst07=GT01/GT04`. The exact source URL, retrieval time,
byte size, SHA-256 and filters are in
`data/packs/eu-nl-de-be-2024/manifest.yaml`. The official response contains
GT01=31 and GT04=13 thousand tonnes (44,000 metric tonnes total), with no
monetary observation. An initial GT04/GT08 request returned no GT08 observation;
GT01 was chosen after checking the same unfiltered detailed-goods extract.

`geo=BE` identifies the reporting country, not a country traversed by every
shipment. This is cross-trade by Belgian-registered carriers loading in NL and
unloading in DE, **not all NL→DE freight**. The Rotterdam–Ruhr–Frankfurt path
is a representative route: country-level Eurostat OD cells cannot establish
specific origins, destinations or actual roads taken.

GDACS is an official July 2024 flood-search GeoJSON snapshot, fixed by the
second manifest in the same directory. It contains 48 features; the ETL selects
three with `affectedcountries.iso2` in NL/DE/BE. Their search geometries are
event centroids, not flood footprints. There is no claimed intersection with
the future EU graph. Neither raw file is committed; both are under ignored
`data/raw/week-10-eu/`. `python -m scripts.fetch_week10_sources all` downloads
them only if absent and rejects any current upstream response whose bytes no
longer match the pinned manifest. Preserve the original bytes externally for
future reruns; a changed upstream response requires a new reviewed release.

## Commands

```powershell
python -m scripts.fetch_week10_sources all
python -m etl.cli ingest eurostat `
  --manifest data/packs/eu-nl-de-be-2024/manifest.yaml `
  --input data/raw/week-10-eu/eurostat-road-go-cta-gtt-2024-gt01-gt04.json `
  --state-path data/processed/week-10-eurostat-state.json `
  --report-json data/processed/week-10-eurostat-report.json
python -m etl.cli ingest gdacs-geojson `
  --manifest data/packs/eu-nl-de-be-2024/gdacs-manifest.yaml `
  --input data/raw/week-10-eu/gdacs-floods-2024-jul09-jul24.json `
  --report-json data/processed/week-10-gdacs-report.json
```

For a disposable migrated PostgreSQL database, pass `--database-url` to each
ingest command. First run the Eurostat command with `--prepare-only`: this
validates the pinned input and creates the freight release and NST mappings,
printing its `source_release_id`. Participant №1 must separately register a
reviewed boundary release with **real country zone polygons** identified by
`source_record_id=NL` and `DE`. Pass that release as `--zone-release-id` to the
normal Eurostat DB load; the freight and boundary releases have distinct
provenance.
It fails with `MissingFreightMapping` and rolls back if either zone or commodity
mapping is absent. The transaction never substitutes a country centroid or a
synthetic polygon. Exact repeat loads skip unchanged rows; changed rows under
the same freight release fail. A different source snapshot needs a new manifest and
release. GDACS DB load creates its separate source release, events and original
centroid points atomically. It does not calculate impacts or invent footprints.

## Team integration and acceptance

- №1 reviews `GT01→agriculture` and `GT04→food`, zone geometry provenance,
  `NULL` monetary fields, period/release-scoped SQL, EU map and charts. The
  source meanings follow the [official NST 2007 classification](https://eur-lex.europa.eu/eli/reg/2007/1304/oj/eng/pdf).
  The existing MVP `app.*` demo tables are not a live view of these core records;
  №1 must expose the EU records through the same API/UI without changing the
  public response shapes.
- №2 loads a versioned EU OSM graph and zone connectors, tests a representative
  Rotterdam–Ruhr–Frankfurt route and performance, then coordinates its manifest
  and router registration. The pack remains `planned` without that verified
  graph. A graph snapshot is loaded completely before OD assignment; a changed
  published snapshot or assignment needs a new version.
- №3 validates both pinned ETL runs, reruns them on the same disposable DB,
  checks exact release and period selection in exposure, confirms EU ML returns
  an explicit unavailable result and reruns the frozen US `dev-mini` checks.
  GDACS centroid points are not sufficient for a flood-exposure claim.
- Rebase on the integrated `main`, rerun Python, DB, native, frontend, OpenAPI
  and clean Compose checks, and request №1 review for ETL/DB and №2 review for
  any router boundary. Raw inputs and model artifacts stay outside Git.

The local source-only checks passed: Eurostat 2 accepted/0 rejected and GDACS
3 selected/45 outside scope. No PostgreSQL or Docker engine was available in
the local session. The end-to-end EU graph, frontend and real-data exposure
acceptance remain team integration gates.
