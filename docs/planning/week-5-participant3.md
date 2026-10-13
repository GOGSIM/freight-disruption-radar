# Week 5 — participant 3

Owner: participant №3, Python Backend / ETL / hazards.

## Implemented in this slice

- Added a Week 5 hazard provider that normalizes local sample NOAA, FEMA, and
  GDACS inputs into one API-shaped hazard record model.
- Added taxonomy normalization:
  - NOAA coastal/flash flood events -> `flood`;
  - FEMA severe storm events -> `storm`;
  - GDACS tropical cyclone alerts -> `storm`.
- Added date normalization to UTC-aware datetimes.
- Added geometry normalization:
  - NOAA bbox -> GeoJSON polygon;
  - FEMA designated-area centroid -> GeoJSON point;
  - GDACS source geometry -> GeoJSON passthrough.
- Added ETL CLI support:

```sh
python -m etl.cli ingest hazards --manifest data/sample/dev-mini/manifest.yaml
```

- Added `/api/v1/hazards` filters for:
  - `bbox=min_lon,min_lat,max_lon,max_lat`;
  - `time_from`;
  - `time_to`;
  - `type`.
- Updated hazard fixture contracts and demo state so detail responses expose
  `source`, `geometry_method`, and `confidence`.

## Current behavior

The dev-mini sample contains three normalized hazards:

- `dev-mini:gdacs:TC-2026-0001` — storm polygon.
- `dev-mini:fema:DR-4700-TX` — storm centroid.
- `dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD` — flood polygon.

Example:

```sh
python -m etl.cli ingest hazards --manifest data/sample/dev-mini/manifest.yaml
```

prints:

```text
hazards ingest ok: records=3 sources=fema,gdacs,noaa types=flood,storm
```

## Limits that remain outside this repo state

- This slice does not add the Week 5 hazard database migration; the DB hazard
  schema is owned by participant №1.
- NOAA/FEMA/GDACS production downloads are not wired yet; this is the local
  reproducible normalization boundary.
- The W5 branch is based on the current W4 branch because W4 is not merged yet.
