# W15 EU source and ETL guide

The W15 demonstration combines four separate releases: the offline normalized
EU OSM routing archive already in Git and three original GISCO, Eurostat and
GDACS files packaged as `w15-eu-sources.zip` outside Git. The source archive
has an exact size and SHA-256 in
`contracts/data-packs/eu-nl-de-be-2024/demo-archive.json`; each member is checked
again against its own source manifest before any DB load. These checks prevent
an updated upstream response from silently changing the demo.

| Source | Role | Important meaning |
| --- | --- | --- |
| GISCO 2024 | NL and DE country polygons | Real country boundaries, not road impact geometry. |
| Eurostat `road_go_cta_gtt` | GT01 and GT04, 2024, BE-reported NL→DE cross-trade | 44,000 tonnes by Belgian operators, not all NL→DE traffic; no monetary value. |
| GDACS July 2024 flood search | Three selected NL/DE/BE events | Search points are centroids, not flood footprints. |
| EU OSM release | Static major-road graph | Representative routing, not verified HGV shipment paths. |

`uv run python -m scripts.bootstrap_demo` downloads the verified release asset,
starts Compose, copies the three source files to the API container, prepares the
Eurostat release and commodity mapping, loads GISCO zones, then loads Eurostat
flows and GDACS events. The generated report is
`data/processed/w15-rehearsal.json`. On a private GitHub repository, set
`GITHUB_TOKEN` to a repository read token before the first download. To use a
locally transferred archive, pass `--archive PATH`; the same archive checksum
is enforced. Repeated runs reuse matching releases and must not add duplicate
flows or events. A mismatched release is rejected rather than overwritten.

`scripts.week15_sources package` is the maintainer command for making the
deterministic release ZIP from the three original, already verified files in
`data/raw/week-10-eu/`. Publish that file as the asset named in the archive
manifest and compare the printed digest before release. Raw inputs, local
reports, DB dumps and binary models remain ignored by Git.

On failure, inspect the failing source name and manifest first. A checksum
failure means the bytes are not the approved release; obtain the saved original
archive or make a new reviewed source version. A `409` from `/international`
means one of the pinned releases or mappings is missing or inconsistent. A
`503` means a required service is unavailable. Do not substitute synthetic
values into the EU response. The source manifest records the pinned selection,
period, reporting country and commodity categories used by this import.
