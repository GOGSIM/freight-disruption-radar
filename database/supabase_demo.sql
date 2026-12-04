create extension if not exists postgis with schema extensions;

create schema if not exists app;

create table if not exists app.data_packs (
  id text primary key,
  name text not null,
  status text not null check (status in ('ready', 'planned')),
  graph_version text
);

create table if not exists app.freight_summary (
  data_pack text primary key references app.data_packs(id) on delete cascade,
  total_tonnage double precision not null,
  total_value_usd double precision not null,
  flow_count integer not null
);

create table if not exists app.freight_summary_commodities (
  data_pack text not null references app.freight_summary(data_pack) on delete cascade,
  code text not null,
  name text not null,
  tonnage double precision not null,
  primary key (data_pack, code)
);

create table if not exists app.hazards (
  id text primary key,
  type text not null,
  severity double precision check (severity >= 0 and severity <= 1),
  start_at timestamptz not null,
  end_at timestamptz,
  source text not null default 'api',
  geometry_method text not null default 'geojson',
  confidence double precision not null default 1 check (confidence >= 0 and confidence <= 1),
  geometry jsonb not null
);

-- Align existing demo-state installations with the nullable hazard API contract.
alter table app.hazards alter column severity drop not null;

create table if not exists app.hazard_exposures (
  hazard_id text primary key references app.hazards(id) on delete cascade,
  affected_edge_ids integer[] not null default '{}',
  affected_edge_count integer not null default 0,
  exposed_tonnage double precision not null default 0,
  exposed_value_usd double precision not null default 0
);

create table if not exists app.hazard_exposure_commodities (
  hazard_id text not null references app.hazard_exposures(hazard_id) on delete cascade,
  code text not null,
  tonnage double precision not null,
  primary key (hazard_id, code)
);

create table if not exists app.risk_prediction (
  id integer primary key default 1 check (id = 1),
  entity_type text not null,
  entity_id integer not null,
  probability double precision not null check (probability >= 0 and probability <= 1),
  model_version text not null,
  predicted_at timestamptz not null,
  top_factors jsonb not null default '[]'::jsonb
);

create table if not exists app.route_comparison (
  data_pack text primary key references app.data_packs(id) on delete cascade,
  response jsonb not null
);

insert into app.data_packs (id, name, status, graph_version)
values
  ('dev-mini', 'Development Mini Pack', 'ready', 'dev-mini-v1'),
  ('us-gulf', 'US Gulf', 'planned', null)
on conflict (id) do update set
  name = excluded.name,
  status = excluded.status,
  graph_version = excluded.graph_version;

insert into app.freight_summary (data_pack, total_tonnage, total_value_usd, flow_count)
values ('dev-mini', 150000.0, 240000000.0, 2)
on conflict (data_pack) do update set
  total_tonnage = excluded.total_tonnage,
  total_value_usd = excluded.total_value_usd,
  flow_count = excluded.flow_count;

insert into app.freight_summary_commodities (data_pack, code, name, tonnage)
values
  ('dev-mini', 'FOOD', 'Food', 90000.0),
  ('dev-mini', 'CHEM', 'Chemicals', 60000.0)
on conflict (data_pack, code) do update set
  name = excluded.name,
  tonnage = excluded.tonnage;

delete from app.hazards
where id = 'haz-1' and source = 'fixture';

insert into app.hazards (
  id,
  type,
  severity,
  start_at,
  end_at,
  source,
  geometry_method,
  confidence,
  geometry
)
values
  (
    'dev-mini:gdacs:TC-2026-0001',
    'storm',
    0.65,
    '2026-09-13T06:00:00Z',
    '2026-09-17T06:00:00Z',
    'gdacs',
    'source-geojson',
    0.8,
    '{"type":"Polygon","coordinates":[[[-95.5,29.65],[-95.2,29.65],[-95.2,29.9],[-95.5,29.9],[-95.5,29.65]]]}'::jsonb
  ),
  (
    'dev-mini:fema:DR-4700-TX',
    'storm',
    0.7,
    '2026-09-14T00:00:00Z',
    '2026-09-18T00:00:00Z',
    'fema',
    'designated-area-centroid',
    0.55,
    '{"type":"Point","coordinates":[-95.3698,29.7604],"properties":{"state":"TX","designated_area":"Harris County"}}'::jsonb
  ),
  (
    'dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD',
    'flood',
    0.81,
    '2026-09-15T12:00:00Z',
    '2026-09-16T12:00:00Z',
    'noaa',
    'bbox',
    0.72,
    '{"type":"Polygon","coordinates":[[[-95.382,29.745],[-95.358,29.745],[-95.358,29.755],[-95.382,29.755],[-95.382,29.745]]]}'::jsonb
  )
on conflict (id) do update set
  type = excluded.type,
  severity = excluded.severity,
  start_at = excluded.start_at,
  end_at = excluded.end_at,
  source = excluded.source,
  geometry_method = excluded.geometry_method,
  confidence = excluded.confidence,
  geometry = excluded.geometry;

insert into app.hazard_exposures (
  hazard_id,
  affected_edge_ids,
  affected_edge_count,
  exposed_tonnage,
  exposed_value_usd
)
values (
  'dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD',
  array[101, 103, 105],
  3,
  150000.0,
  240000000.0
)
on conflict (hazard_id) do update set
  affected_edge_ids = excluded.affected_edge_ids,
  affected_edge_count = excluded.affected_edge_count,
  exposed_tonnage = excluded.exposed_tonnage,
  exposed_value_usd = excluded.exposed_value_usd;

insert into app.hazard_exposure_commodities (hazard_id, code, tonnage)
values
  ('dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD', 'FOOD', 90000.0),
  ('dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD', 'CHEM', 60000.0)
on conflict (hazard_id, code) do update set
  tonnage = excluded.tonnage;

insert into app.risk_prediction (
  id,
  entity_type,
  entity_id,
  probability,
  model_version,
  predicted_at,
  top_factors
)
values (
  1,
  'road_edge',
  103,
  0.81,
  'fixture-risk-v1',
  '2026-09-15T15:00:00Z',
  '[{"feature":"hazard_severity","contribution":0.19},{"feature":"annual_tonnage_on_edge","contribution":0.11}]'::jsonb
)
on conflict (id) do update set
  entity_type = excluded.entity_type,
  entity_id = excluded.entity_id,
  probability = excluded.probability,
  model_version = excluded.model_version,
  predicted_at = excluded.predicted_at,
  top_factors = excluded.top_factors;

insert into app.route_comparison (data_pack, response)
values (
  'dev-mini',
  '{
    "shortest": {
      "edge_ids": ["101", "103", "105"],
      "distance_m": 3000.0,
      "weighted_risk": 0.72,
      "max_edge_risk": 0.81,
      "geometry": {"type":"LineString","coordinates":[[-95.4,29.75],[-95.38,29.75],[-95.36,29.75],[-95.34,29.75]]}
    },
    "safest": {
      "edge_ids": ["107", "109", "111"],
      "distance_m": 3600.0,
      "weighted_risk": 0.18,
      "max_edge_risk": 0.2,
      "geometry": {"type":"LineString","coordinates":[[-95.4,29.75],[-95.38,29.77],[-95.36,29.77],[-95.34,29.75]]}
    },
    "graph_version": "dev-mini-v1",
    "risk_version": "fixture-risk-v1"
  }'::jsonb
)
on conflict (data_pack) do update set
  response = excluded.response
-- Repair only the exact old demo fixture. Preserve admin-saved/custom routes,
-- including their metrics and IDs, rather than overwriting them on every start.
where app.route_comparison.response = jsonb_set(
  jsonb_set(excluded.response, '{shortest,edge_ids}', '[101,103,105]'::jsonb),
  '{safest,edge_ids}', '[107,109,111]'::jsonb
);
