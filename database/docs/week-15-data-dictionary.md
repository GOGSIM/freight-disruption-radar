# Словарь установленной БД — Week 15

Автоматически получен из PostgreSQL после Alembic upgrade head.

Revision: `202611160001`.

Область: meta/core/analytics/ml. Демонстрационная схема app и объекты PostGIS не входят в доменную модель. Семантика и единицы: [руководство](week-15-database.md).

Для views NOT NULL отражает каталог, а не гарантию отсутствия NULL в результате.

## analytics.hazard_road_impacts

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| run_id | bigint | True | — |
| edge_id | bigint | True | — |
| network_release_id | bigint | True | — |
| graph_version | text | True | — |
| full_edge_length_m | double precision | True | — |
| distance_m | double precision | True | — |

### constraints

**hazard_road_impacts_distance_m_check**

```sql
CHECK (((distance_m >= (0)::double precision) AND (distance_m < 'Infinity'::double precision)))
```

**hazard_road_impacts_distance_m_not_null**

```sql
NOT NULL distance_m
```

**hazard_road_impacts_edge_id_network_release_id_graph_versi_fkey**

```sql
FOREIGN KEY (edge_id, network_release_id, graph_version) REFERENCES core.road_edges(id, network_release_id, graph_version)
```

**hazard_road_impacts_edge_id_not_null**

```sql
NOT NULL edge_id
```

**hazard_road_impacts_full_edge_length_m_check**

```sql
CHECK (((full_edge_length_m > (0)::double precision) AND (full_edge_length_m < 'Infinity'::double precision)))
```

**hazard_road_impacts_full_edge_length_m_not_null**

```sql
NOT NULL full_edge_length_m
```

**hazard_road_impacts_graph_version_not_null**

```sql
NOT NULL graph_version
```

**hazard_road_impacts_network_release_id_not_null**

```sql
NOT NULL network_release_id
```

**hazard_road_impacts_pkey**

```sql
PRIMARY KEY (run_id, edge_id)
```

**hazard_road_impacts_run_id_network_release_id_graph_versio_fkey**

```sql
FOREIGN KEY (run_id, network_release_id, graph_version) REFERENCES analytics.impact_runs(id, network_release_id, graph_version) ON DELETE CASCADE
```

**hazard_road_impacts_run_id_not_null**

```sql
NOT NULL run_id
```


### indexes

**hazard_road_impacts_pkey**

```sql
CREATE UNIQUE INDEX hazard_road_impacts_pkey ON analytics.hazard_road_impacts USING btree (run_id, edge_id)
```

**ix_impacts_edge**

```sql
CREATE INDEX ix_impacts_edge ON analytics.hazard_road_impacts USING btree (edge_id, network_release_id, graph_version)
```


### triggers

Нет.
## analytics.impact_runs

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | — |
| hazard_id | bigint | True | — |
| network_release_id | bigint | True | — |
| graph_version | text | True | — |
| impact_version | text | True | — |
| method | text | True | — |
| buffer_m | double precision | True | — |
| computed_at | timestamp with time zone | True | now() |

### constraints

**impact_runs_buffer_m_check**

```sql
CHECK (((buffer_m >= (0)::double precision) AND (buffer_m < 'Infinity'::double precision)))
```

**impact_runs_buffer_m_not_null**

```sql
NOT NULL buffer_m
```

**impact_runs_check**

```sql
CHECK (((method <> 'intersects'::text) OR (buffer_m = (0)::double precision)))
```

**impact_runs_computed_at_not_null**

```sql
NOT NULL computed_at
```

**impact_runs_graph_version_check**

```sql
CHECK ((btrim(graph_version) <> ''::text))
```

**impact_runs_graph_version_not_null**

```sql
NOT NULL graph_version
```

**impact_runs_hazard_id_fkey**

```sql
FOREIGN KEY (hazard_id) REFERENCES core.hazard_events(id)
```

**impact_runs_hazard_id_network_release_id_graph_version_impa_key**

```sql
UNIQUE (hazard_id, network_release_id, graph_version, impact_version)
```

**impact_runs_hazard_id_not_null**

```sql
NOT NULL hazard_id
```

**impact_runs_id_network_release_id_graph_version_key**

```sql
UNIQUE (id, network_release_id, graph_version)
```

**impact_runs_id_not_null**

```sql
NOT NULL id
```

**impact_runs_impact_version_check**

```sql
CHECK ((btrim(impact_version) <> ''::text))
```

**impact_runs_impact_version_not_null**

```sql
NOT NULL impact_version
```

**impact_runs_method_check**

```sql
CHECK ((method = ANY (ARRAY['intersects'::text, 'dwithin'::text])))
```

**impact_runs_method_not_null**

```sql
NOT NULL method
```

**impact_runs_network_release_id_fkey**

```sql
FOREIGN KEY (network_release_id) REFERENCES meta.dataset_releases(id)
```

**impact_runs_network_release_id_not_null**

```sql
NOT NULL network_release_id
```

**impact_runs_pkey**

```sql
PRIMARY KEY (id)
```


### indexes

**impact_runs_hazard_id_network_release_id_graph_version_impa_key**

```sql
CREATE UNIQUE INDEX impact_runs_hazard_id_network_release_id_graph_version_impa_key ON analytics.impact_runs USING btree (hazard_id, network_release_id, graph_version, impact_version)
```

**impact_runs_id_network_release_id_graph_version_key**

```sql
CREATE UNIQUE INDEX impact_runs_id_network_release_id_graph_version_key ON analytics.impact_runs USING btree (id, network_release_id, graph_version)
```

**impact_runs_pkey**

```sql
CREATE UNIQUE INDEX impact_runs_pkey ON analytics.impact_runs USING btree (id)
```

**ix_impact_runs_network**

```sql
CREATE INDEX ix_impact_runs_network ON analytics.impact_runs USING btree (network_release_id, graph_version)
```


### triggers

Нет.
## analytics.mv_edge_freight_load

Тип: `m` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| edge_id | bigint | False | — |
| network_release_id | bigint | False | — |
| graph_version | text | False | — |
| assignment_version | text | False | — |
| freight_release_id | bigint | False | — |
| period_start | date | False | — |
| period_end | date | False | — |
| commodity_id | bigint | False | — |
| flow_count | bigint | False | — |
| tonnage | numeric | False | — |

### constraints

Нет.

### indexes

**uq_edge_freight_load**

```sql
CREATE UNIQUE INDEX uq_edge_freight_load ON analytics.mv_edge_freight_load USING btree (edge_id, network_release_id, graph_version, assignment_version, freight_release_id, period_start, period_end, commodity_id)
```


### triggers

Нет.

### View SQL

```sql
 SELECT r.edge_id,
    a.network_release_id,
    a.graph_version,
    a.assignment_version,
    f.source_release_id AS freight_release_id,
    f.period_start,
    f.period_end,
    f.commodity_id,
    count(*) AS flow_count,
    sum(f.tonnage) AS tonnage
   FROM ( SELECT DISTINCT od_route_edges.assignment_id,
            od_route_edges.edge_id
           FROM analytics.od_route_edges) r
     JOIN analytics.od_route_assignments a ON a.id = r.assignment_id AND a.status = 'ok'::text
     JOIN core.freight_flows f ON f.origin_zone_id = a.origin_zone_id AND f.destination_zone_id = a.destination_zone_id
     JOIN core.transport_modes m ON m.id = f.transport_mode_id AND m.code = 'road'::text
  GROUP BY r.edge_id, a.network_release_id, a.graph_version, a.assignment_version, f.source_release_id, f.period_start, f.period_end, f.commodity_id;
```

## analytics.od_route_assignments

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | — |
| origin_zone_id | bigint | True | — |
| destination_zone_id | bigint | True | — |
| network_release_id | bigint | True | — |
| graph_version | text | True | — |
| origin_connector_id | bigint | True | — |
| destination_connector_id | bigint | True | — |
| assignment_version | text | True | — |
| status | text | True | — |
| distance_m | double precision | False | — |
| computed_at | timestamp with time zone | True | now() |
| created_xid | xid8 | False | — |

### constraints

**od_assignment_valid**

```sql
TRIGGER DEFERRABLE INITIALLY DEFERRED
```

**od_route_assignments_assignment_version_check**

```sql
CHECK ((assignment_version ~ '[^[:space:]]'::text))
```

**od_route_assignments_assignment_version_not_null**

```sql
NOT NULL assignment_version
```

**od_route_assignments_check**

```sql
CHECK ((((status = 'ok'::text) AND (distance_m IS NOT NULL) AND (distance_m >= (0)::double precision) AND (distance_m < 'Infinity'::double precision)) OR ((status <> 'ok'::text) AND (distance_m IS NULL))))
```

**od_route_assignments_computed_at_not_null**

```sql
NOT NULL computed_at
```

**od_route_assignments_destination_connector_id_destination__fkey**

```sql
FOREIGN KEY (destination_connector_id, destination_zone_id, network_release_id, graph_version) REFERENCES core.zone_connectors(id, zone_id, network_release_id, graph_version)
```

**od_route_assignments_destination_connector_id_not_null**

```sql
NOT NULL destination_connector_id
```

**od_route_assignments_destination_zone_id_fkey**

```sql
FOREIGN KEY (destination_zone_id) REFERENCES core.freight_zones(id)
```

**od_route_assignments_destination_zone_id_not_null**

```sql
NOT NULL destination_zone_id
```

**od_route_assignments_graph_version_check**

```sql
CHECK ((graph_version ~ '[^[:space:]]'::text))
```

**od_route_assignments_graph_version_not_null**

```sql
NOT NULL graph_version
```

**od_route_assignments_id_network_release_id_graph_version_key**

```sql
UNIQUE (id, network_release_id, graph_version)
```

**od_route_assignments_id_not_null**

```sql
NOT NULL id
```

**od_route_assignments_network_release_id_fkey**

```sql
FOREIGN KEY (network_release_id) REFERENCES meta.dataset_releases(id)
```

**od_route_assignments_network_release_id_not_null**

```sql
NOT NULL network_release_id
```

**od_route_assignments_origin_connector_id_not_null**

```sql
NOT NULL origin_connector_id
```

**od_route_assignments_origin_connector_id_origin_zone_id_ne_fkey**

```sql
FOREIGN KEY (origin_connector_id, origin_zone_id, network_release_id, graph_version) REFERENCES core.zone_connectors(id, zone_id, network_release_id, graph_version)
```

**od_route_assignments_origin_zone_id_destination_zone_id_net_key**

```sql
UNIQUE (origin_zone_id, destination_zone_id, network_release_id, graph_version, assignment_version)
```

**od_route_assignments_origin_zone_id_fkey**

```sql
FOREIGN KEY (origin_zone_id) REFERENCES core.freight_zones(id)
```

**od_route_assignments_origin_zone_id_not_null**

```sql
NOT NULL origin_zone_id
```

**od_route_assignments_pkey**

```sql
PRIMARY KEY (id)
```

**od_route_assignments_status_check**

```sql
CHECK ((status = ANY (ARRAY['ok'::text, 'unreachable'::text, 'unresolved'::text])))
```

**od_route_assignments_status_not_null**

```sql
NOT NULL status
```


### indexes

**ix_od_assignments_destination**

```sql
CREATE INDEX ix_od_assignments_destination ON analytics.od_route_assignments USING btree (destination_zone_id)
```

**ix_od_assignments_destination_connector**

```sql
CREATE INDEX ix_od_assignments_destination_connector ON analytics.od_route_assignments USING btree (destination_connector_id, destination_zone_id, network_release_id, graph_version)
```

**ix_od_assignments_network**

```sql
CREATE INDEX ix_od_assignments_network ON analytics.od_route_assignments USING btree (network_release_id, graph_version, assignment_version)
```

**ix_od_assignments_origin_connector**

```sql
CREATE INDEX ix_od_assignments_origin_connector ON analytics.od_route_assignments USING btree (origin_connector_id, origin_zone_id, network_release_id, graph_version)
```

**od_route_assignments_id_network_release_id_graph_version_key**

```sql
CREATE UNIQUE INDEX od_route_assignments_id_network_release_id_graph_version_key ON analytics.od_route_assignments USING btree (id, network_release_id, graph_version)
```

**od_route_assignments_origin_zone_id_destination_zone_id_net_key**

```sql
CREATE UNIQUE INDEX od_route_assignments_origin_zone_id_destination_zone_id_net_key ON analytics.od_route_assignments USING btree (origin_zone_id, destination_zone_id, network_release_id, graph_version, assignment_version)
```

**od_route_assignments_pkey**

```sql
CREATE UNIQUE INDEX od_route_assignments_pkey ON analytics.od_route_assignments USING btree (id)
```


### triggers

**od_assignment_immutable**

```sql
CREATE TRIGGER od_assignment_immutable BEFORE INSERT OR DELETE OR UPDATE ON analytics.od_route_assignments FOR EACH ROW EXECUTE FUNCTION analytics.guard_assignment()
```

**od_assignment_valid**

```sql
CREATE CONSTRAINT TRIGGER od_assignment_valid AFTER INSERT OR UPDATE ON analytics.od_route_assignments DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION analytics.check_od_route()
```

**od_no_truncate**

```sql
CREATE TRIGGER od_no_truncate BEFORE TRUNCATE ON analytics.od_route_assignments FOR EACH STATEMENT EXECUTE FUNCTION analytics.reject_route_truncate()
```

## analytics.od_route_edges

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| assignment_id | bigint | True | — |
| sequence_no | integer | True | — |
| edge_id | bigint | True | — |
| network_release_id | bigint | True | — |
| graph_version | text | True | — |

### constraints

**od_edges_valid**

```sql
TRIGGER DEFERRABLE INITIALLY DEFERRED
```

**od_route_edges_assignment_id_network_release_id_graph_vers_fkey**

```sql
FOREIGN KEY (assignment_id, network_release_id, graph_version) REFERENCES analytics.od_route_assignments(id, network_release_id, graph_version) ON DELETE CASCADE
```

**od_route_edges_assignment_id_not_null**

```sql
NOT NULL assignment_id
```

**od_route_edges_edge_id_network_release_id_graph_version_fkey**

```sql
FOREIGN KEY (edge_id, network_release_id, graph_version) REFERENCES core.road_edges(id, network_release_id, graph_version)
```

**od_route_edges_edge_id_not_null**

```sql
NOT NULL edge_id
```

**od_route_edges_graph_version_not_null**

```sql
NOT NULL graph_version
```

**od_route_edges_network_release_id_not_null**

```sql
NOT NULL network_release_id
```

**od_route_edges_pkey**

```sql
PRIMARY KEY (assignment_id, sequence_no)
```

**od_route_edges_sequence_no_check**

```sql
CHECK ((sequence_no >= 0))
```

**od_route_edges_sequence_no_not_null**

```sql
NOT NULL sequence_no
```


### indexes

**ix_od_route_edges_edge**

```sql
CREATE INDEX ix_od_route_edges_edge ON analytics.od_route_edges USING btree (edge_id, network_release_id, graph_version)
```

**od_route_edges_pkey**

```sql
CREATE UNIQUE INDEX od_route_edges_pkey ON analytics.od_route_edges USING btree (assignment_id, sequence_no)
```


### triggers

**od_edges_valid**

```sql
CREATE CONSTRAINT TRIGGER od_edges_valid AFTER INSERT OR DELETE OR UPDATE ON analytics.od_route_edges DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION analytics.check_od_route()
```

**od_no_truncate**

```sql
CREATE TRIGGER od_no_truncate BEFORE TRUNCATE ON analytics.od_route_edges FOR EACH STATEMENT EXECUTE FUNCTION analytics.reject_route_truncate()
```

**od_route_edges_immutable**

```sql
CREATE TRIGGER od_route_edges_immutable BEFORE INSERT OR DELETE OR UPDATE ON analytics.od_route_edges FOR EACH ROW EXECUTE FUNCTION analytics.guard_assignment_edges()
```

## analytics.route_graph_snapshots

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| network_release_id | bigint | True | — |
| graph_version | text | True | — |
| sealed | boolean | True | false |

### constraints

**route_graph_snapshots_graph_version_check**

```sql
CHECK ((graph_version ~ '[^[:space:]]'::text))
```

**route_graph_snapshots_graph_version_not_null**

```sql
NOT NULL graph_version
```

**route_graph_snapshots_network_release_id_fkey**

```sql
FOREIGN KEY (network_release_id) REFERENCES meta.dataset_releases(id)
```

**route_graph_snapshots_network_release_id_not_null**

```sql
NOT NULL network_release_id
```

**route_graph_snapshots_pkey**

```sql
PRIMARY KEY (network_release_id, graph_version)
```

**route_graph_snapshots_sealed_not_null**

```sql
NOT NULL sealed
```


### indexes

**route_graph_snapshots_pkey**

```sql
CREATE UNIQUE INDEX route_graph_snapshots_pkey ON analytics.route_graph_snapshots USING btree (network_release_id, graph_version)
```


### triggers

**od_no_truncate**

```sql
CREATE TRIGGER od_no_truncate BEFORE TRUNCATE ON analytics.route_graph_snapshots FOR EACH STATEMENT EXECUTE FUNCTION analytics.reject_route_truncate()
```

**snapshot_registry_immutable**

```sql
CREATE TRIGGER snapshot_registry_immutable BEFORE DELETE OR UPDATE ON analytics.route_graph_snapshots FOR EACH ROW EXECUTE FUNCTION analytics.guard_snapshot_registry()
```

## analytics.scenario_edge_overrides

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| scenario_id | uuid | True | — |
| edge_id | bigint | True | — |
| blocked | boolean | True | false |
| risk_override | double precision | False | — |

### constraints

**scenario_edge_overrides_blocked_not_null**

```sql
NOT NULL blocked
```

**scenario_edge_overrides_check**

```sql
CHECK (((blocked AND (risk_override IS NULL)) OR ((NOT blocked) AND (risk_override IS NOT NULL) AND ((risk_override >= (0)::double precision) AND (risk_override <= (1)::double precision)) AND (risk_override < 'Infinity'::double precision))))
```

**scenario_edge_overrides_edge_id_not_null**

```sql
NOT NULL edge_id
```

**scenario_edge_overrides_pkey**

```sql
PRIMARY KEY (scenario_id, edge_id)
```

**scenario_edge_overrides_scenario_id_fkey**

```sql
FOREIGN KEY (scenario_id) REFERENCES analytics.scenarios(id) ON DELETE RESTRICT
```

**scenario_edge_overrides_scenario_id_not_null**

```sql
NOT NULL scenario_id
```


### indexes

**scenario_edge_overrides_pkey**

```sql
CREATE UNIQUE INDEX scenario_edge_overrides_pkey ON analytics.scenario_edge_overrides USING btree (scenario_id, edge_id)
```


### triggers

**scenario_overrides_immutable**

```sql
CREATE TRIGGER scenario_overrides_immutable BEFORE DELETE OR UPDATE ON analytics.scenario_edge_overrides FOR EACH ROW EXECUTE FUNCTION analytics.reject_scenario_mutation()
```

**scenario_overrides_no_late_insert**

```sql
CREATE TRIGGER scenario_overrides_no_late_insert BEFORE INSERT ON analytics.scenario_edge_overrides FOR EACH ROW EXECUTE FUNCTION analytics.reject_late_scenario_override()
```

## analytics.scenario_results

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | uuid | True | — |
| scenario_id | uuid | True | — |
| status | text | True | — |
| graph_version | text | True | — |
| risk_version | text | True | — |
| request | jsonb | True | — |
| response | jsonb | True | — |
| created_at | timestamp with time zone | True | now() |

### constraints

**scenario_results_created_at_not_null**

```sql
NOT NULL created_at
```

**scenario_results_graph_version_not_null**

```sql
NOT NULL graph_version
```

**scenario_results_id_not_null**

```sql
NOT NULL id
```

**scenario_results_pkey**

```sql
PRIMARY KEY (id)
```

**scenario_results_request_not_null**

```sql
NOT NULL request
```

**scenario_results_response_not_null**

```sql
NOT NULL response
```

**scenario_results_risk_version_not_null**

```sql
NOT NULL risk_version
```

**scenario_results_scenario_id_fkey**

```sql
FOREIGN KEY (scenario_id) REFERENCES analytics.scenarios(id) ON DELETE RESTRICT
```

**scenario_results_scenario_id_not_null**

```sql
NOT NULL scenario_id
```

**scenario_results_status_check**

```sql
CHECK ((status = ANY (ARRAY['ok'::text, 'unreachable'::text])))
```

**scenario_results_status_not_null**

```sql
NOT NULL status
```


### indexes

**ix_scenario_results_scenario**

```sql
CREATE INDEX ix_scenario_results_scenario ON analytics.scenario_results USING btree (scenario_id, created_at DESC)
```

**scenario_results_pkey**

```sql
CREATE UNIQUE INDEX scenario_results_pkey ON analytics.scenario_results USING btree (id)
```


### triggers

**scenario_results_immutable**

```sql
CREATE TRIGGER scenario_results_immutable BEFORE DELETE OR UPDATE ON analytics.scenario_results FOR EACH ROW EXECUTE FUNCTION analytics.reject_scenario_mutation()
```

## analytics.scenarios

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | uuid | True | — |
| name | text | True | — |
| data_pack | text | True | — |
| graph_version | text | True | — |
| network_release_id | bigint | True | — |
| published | boolean | True | false |
| created_at | timestamp with time zone | True | now() |

### constraints

**scenarios_created_at_not_null**

```sql
NOT NULL created_at
```

**scenarios_data_pack_check**

```sql
CHECK ((data_pack ~ '[^[:space:]]'::text))
```

**scenarios_data_pack_not_null**

```sql
NOT NULL data_pack
```

**scenarios_graph_version_check**

```sql
CHECK ((graph_version ~ '[^[:space:]]'::text))
```

**scenarios_graph_version_not_null**

```sql
NOT NULL graph_version
```

**scenarios_id_not_null**

```sql
NOT NULL id
```

**scenarios_name_check**

```sql
CHECK (((length(btrim(name)) >= 1) AND (length(btrim(name)) <= 80)))
```

**scenarios_name_not_null**

```sql
NOT NULL name
```

**scenarios_network_release_id_not_null**

```sql
NOT NULL network_release_id
```

**scenarios_pkey**

```sql
PRIMARY KEY (id)
```

**scenarios_published_not_null**

```sql
NOT NULL published
```


### indexes

**scenarios_pkey**

```sql
CREATE UNIQUE INDEX scenarios_pkey ON analytics.scenarios USING btree (id)
```


### triggers

**scenarios_immutable**

```sql
CREATE TRIGGER scenarios_immutable BEFORE DELETE OR UPDATE ON analytics.scenarios FOR EACH ROW EXECUTE FUNCTION analytics.reject_scenario_mutation()
```

## core.commodities

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | nextval('core.commodities_id_seq'::regclass) |
| code | text | True | — |
| name | text | True | — |
| description | text | False | — |

### constraints

**ck_commodities_code_lower**

```sql
CHECK ((code = lower(code)))
```

**ck_commodities_code_nonblank**

```sql
CHECK ((btrim(code) <> ''::text))
```

**ck_commodities_name_nonblank**

```sql
CHECK ((btrim(name) <> ''::text))
```

**commodities_code_not_null**

```sql
NOT NULL code
```

**commodities_id_not_null**

```sql
NOT NULL id
```

**commodities_name_not_null**

```sql
NOT NULL name
```

**pk_commodities**

```sql
PRIMARY KEY (id)
```

**uq_commodities_code**

```sql
UNIQUE (code)
```


### indexes

**pk_commodities**

```sql
CREATE UNIQUE INDEX pk_commodities ON core.commodities USING btree (id)
```

**uq_commodities_code**

```sql
CREATE UNIQUE INDEX uq_commodities_code ON core.commodities USING btree (code)
```


### triggers

Нет.
## core.commodity_mappings

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | — |
| source_release_id | bigint | True | — |
| coding_scheme | text | True | — |
| source_code | text | True | — |
| commodity_id | bigint | True | — |

### constraints

**ck_commodity_mappings_text**

```sql
CHECK (((coding_scheme ~ '[^[:space:]]'::text) AND (source_code ~ '[^[:space:]]'::text)))
```

**commodity_mappings_coding_scheme_not_null**

```sql
NOT NULL coding_scheme
```

**commodity_mappings_commodity_id_fkey**

```sql
FOREIGN KEY (commodity_id) REFERENCES core.commodities(id) ON DELETE RESTRICT
```

**commodity_mappings_commodity_id_not_null**

```sql
NOT NULL commodity_id
```

**commodity_mappings_id_not_null**

```sql
NOT NULL id
```

**commodity_mappings_pkey**

```sql
PRIMARY KEY (id)
```

**commodity_mappings_source_code_not_null**

```sql
NOT NULL source_code
```

**commodity_mappings_source_release_id_fkey**

```sql
FOREIGN KEY (source_release_id) REFERENCES meta.dataset_releases(id) ON DELETE RESTRICT
```

**commodity_mappings_source_release_id_not_null**

```sql
NOT NULL source_release_id
```

**uq_commodity_mappings_release_scheme_code**

```sql
UNIQUE (source_release_id, coding_scheme, source_code)
```


### indexes

**commodity_mappings_pkey**

```sql
CREATE UNIQUE INDEX commodity_mappings_pkey ON core.commodity_mappings USING btree (id)
```

**ix_commodity_mappings_commodity**

```sql
CREATE INDEX ix_commodity_mappings_commodity ON core.commodity_mappings USING btree (commodity_id)
```

**uq_commodity_mappings_release_scheme_code**

```sql
CREATE UNIQUE INDEX uq_commodity_mappings_release_scheme_code ON core.commodity_mappings USING btree (source_release_id, coding_scheme, source_code)
```


### triggers

Нет.
## core.countries

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | nextval('core.countries_id_seq'::regclass) |
| code | text | True | — |
| name | text | True | — |

### constraints

**ck_countries_code_iso2**

```sql
CHECK ((code ~ '^[A-Z]{2}$'::text))
```

**ck_countries_name_nonblank**

```sql
CHECK ((btrim(name) <> ''::text))
```

**countries_code_not_null**

```sql
NOT NULL code
```

**countries_id_not_null**

```sql
NOT NULL id
```

**countries_name_not_null**

```sql
NOT NULL name
```

**pk_countries**

```sql
PRIMARY KEY (id)
```

**uq_countries_code**

```sql
UNIQUE (code)
```


### indexes

**pk_countries**

```sql
CREATE UNIQUE INDEX pk_countries ON core.countries USING btree (id)
```

**uq_countries_code**

```sql
CREATE UNIQUE INDEX uq_countries_code ON core.countries USING btree (code)
```


### triggers

Нет.
## core.freight_flows

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | — |
| source_release_id | bigint | True | — |
| source_record_id | text | True | — |
| origin_zone_id | bigint | True | — |
| destination_zone_id | bigint | True | — |
| commodity_id | bigint | True | — |
| transport_mode_id | bigint | True | — |
| period_start | date | True | — |
| period_end | date | True | — |
| tonnage | numeric | True | — |
| monetary_value | numeric | False | — |
| currency_code | text | False | — |
| price_basis | text | False | — |

### constraints

**ck_freight_flows_period**

```sql
CHECK ((isfinite(period_start) AND isfinite(period_end) AND (period_end > period_start)))
```

**ck_freight_flows_record**

```sql
CHECK ((source_record_id ~ '[^[:space:]]'::text))
```

**ck_freight_flows_tonnage**

```sql
CHECK (((tonnage >= (0)::numeric) AND (tonnage < 'Infinity'::numeric)))
```

**ck_freight_flows_value**

```sql
CHECK (((monetary_value >= (0)::numeric) AND (monetary_value < 'Infinity'::numeric)))
```

**ck_freight_flows_value_metadata**

```sql
CHECK ((((monetary_value IS NULL) AND (currency_code IS NULL) AND (price_basis IS NULL)) OR ((monetary_value IS NOT NULL) AND (currency_code IS NOT NULL) AND (price_basis IS NOT NULL) AND (currency_code ~ '^[A-Z]{3}$'::text) AND (price_basis ~ '[^[:space:]]'::text))))
```

**freight_flows_commodity_id_fkey**

```sql
FOREIGN KEY (commodity_id) REFERENCES core.commodities(id) ON DELETE RESTRICT
```

**freight_flows_commodity_id_not_null**

```sql
NOT NULL commodity_id
```

**freight_flows_destination_zone_id_fkey**

```sql
FOREIGN KEY (destination_zone_id) REFERENCES core.freight_zones(id) ON DELETE RESTRICT
```

**freight_flows_destination_zone_id_not_null**

```sql
NOT NULL destination_zone_id
```

**freight_flows_id_not_null**

```sql
NOT NULL id
```

**freight_flows_origin_zone_id_fkey**

```sql
FOREIGN KEY (origin_zone_id) REFERENCES core.freight_zones(id) ON DELETE RESTRICT
```

**freight_flows_origin_zone_id_not_null**

```sql
NOT NULL origin_zone_id
```

**freight_flows_period_end_not_null**

```sql
NOT NULL period_end
```

**freight_flows_period_start_not_null**

```sql
NOT NULL period_start
```

**freight_flows_pkey**

```sql
PRIMARY KEY (id)
```

**freight_flows_source_record_id_not_null**

```sql
NOT NULL source_record_id
```

**freight_flows_source_release_id_fkey**

```sql
FOREIGN KEY (source_release_id) REFERENCES meta.dataset_releases(id) ON DELETE RESTRICT
```

**freight_flows_source_release_id_not_null**

```sql
NOT NULL source_release_id
```

**freight_flows_tonnage_not_null**

```sql
NOT NULL tonnage
```

**freight_flows_transport_mode_id_fkey**

```sql
FOREIGN KEY (transport_mode_id) REFERENCES core.transport_modes(id) ON DELETE RESTRICT
```

**freight_flows_transport_mode_id_not_null**

```sql
NOT NULL transport_mode_id
```

**uq_freight_flows_release_record**

```sql
UNIQUE (source_release_id, source_record_id)
```


### indexes

**freight_flows_pkey**

```sql
CREATE UNIQUE INDEX freight_flows_pkey ON core.freight_flows USING btree (id)
```

**ix_freight_flows_commodity**

```sql
CREATE INDEX ix_freight_flows_commodity ON core.freight_flows USING btree (commodity_id)
```

**ix_freight_flows_destination**

```sql
CREATE INDEX ix_freight_flows_destination ON core.freight_flows USING btree (destination_zone_id)
```

**ix_freight_flows_mode**

```sql
CREATE INDEX ix_freight_flows_mode ON core.freight_flows USING btree (transport_mode_id)
```

**ix_freight_flows_origin_destination**

```sql
CREATE INDEX ix_freight_flows_origin_destination ON core.freight_flows USING btree (origin_zone_id, destination_zone_id)
```

**ix_freight_flows_release_period**

```sql
CREATE INDEX ix_freight_flows_release_period ON core.freight_flows USING btree (source_release_id, period_start, period_end)
```

**uq_freight_flows_release_record**

```sql
CREATE UNIQUE INDEX uq_freight_flows_release_record ON core.freight_flows USING btree (source_release_id, source_record_id)
```


### triggers

Нет.
## core.freight_zones

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | — |
| source_release_id | bigint | True | — |
| source_record_id | text | True | — |
| name | text | True | — |
| geom | geometry(MultiPolygon,4326) | True | — |

### constraints

**ck_freight_zones_geom**

```sql
CHECK (((NOT st_isempty(geom)) AND st_isvalid(geom)))
```

**ck_freight_zones_text**

```sql
CHECK (((source_record_id ~ '[^[:space:]]'::text) AND (name ~ '[^[:space:]]'::text)))
```

**ck_freight_zones_wgs84**

```sql
CHECK (((st_xmin(box3d(geom)) >= ('-180'::integer)::double precision) AND (st_xmax(box3d(geom)) <= (180)::double precision) AND (st_ymin(box3d(geom)) >= ('-90'::integer)::double precision) AND (st_ymax(box3d(geom)) <= (90)::double precision)))
```

**freight_zones_geom_not_null**

```sql
NOT NULL geom
```

**freight_zones_id_not_null**

```sql
NOT NULL id
```

**freight_zones_name_not_null**

```sql
NOT NULL name
```

**freight_zones_pkey**

```sql
PRIMARY KEY (id)
```

**freight_zones_source_record_id_not_null**

```sql
NOT NULL source_record_id
```

**freight_zones_source_release_id_fkey**

```sql
FOREIGN KEY (source_release_id) REFERENCES meta.dataset_releases(id) ON DELETE RESTRICT
```

**freight_zones_source_release_id_not_null**

```sql
NOT NULL source_release_id
```

**uq_freight_zones_release_record**

```sql
UNIQUE (source_release_id, source_record_id)
```


### indexes

**freight_zones_pkey**

```sql
CREATE UNIQUE INDEX freight_zones_pkey ON core.freight_zones USING btree (id)
```

**ix_freight_zones_geom**

```sql
CREATE INDEX ix_freight_zones_geom ON core.freight_zones USING gist (geom)
```

**uq_freight_zones_release_record**

```sql
CREATE UNIQUE INDEX uq_freight_zones_release_record ON core.freight_zones USING btree (source_release_id, source_record_id)
```


### triggers

Нет.
## core.hazard_events

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | — |
| source_release_id | bigint | True | — |
| source_record_id | text | True | — |
| hazard_type_id | bigint | True | — |
| start_at | timestamp with time zone | True | — |
| end_at | timestamp with time zone | False | — |
| severity | double precision | False | — |

### constraints

**ck_hazard_events_period**

```sql
CHECK ((isfinite(start_at) AND ((end_at IS NULL) OR (isfinite(end_at) AND (end_at >= start_at)))))
```

**ck_hazard_events_record**

```sql
CHECK ((source_record_id ~ '[^[:space:]]'::text))
```

**ck_hazard_events_severity**

```sql
CHECK (((severity >= (0)::double precision) AND (severity <= (1)::double precision)))
```

**fk_hazard_events_release**

```sql
FOREIGN KEY (source_release_id) REFERENCES meta.dataset_releases(id) ON DELETE RESTRICT
```

**fk_hazard_events_type**

```sql
FOREIGN KEY (hazard_type_id) REFERENCES core.hazard_types(id) ON DELETE RESTRICT
```

**hazard_events_hazard_type_id_not_null**

```sql
NOT NULL hazard_type_id
```

**hazard_events_id_not_null**

```sql
NOT NULL id
```

**hazard_events_source_record_id_not_null**

```sql
NOT NULL source_record_id
```

**hazard_events_source_release_id_not_null**

```sql
NOT NULL source_release_id
```

**hazard_events_start_at_not_null**

```sql
NOT NULL start_at
```

**pk_hazard_events**

```sql
PRIMARY KEY (id)
```

**uq_hazard_events_source**

```sql
UNIQUE (source_release_id, source_record_id)
```


### indexes

**ix_hazard_events_start**

```sql
CREATE INDEX ix_hazard_events_start ON core.hazard_events USING btree (start_at)
```

**ix_hazard_events_type_start**

```sql
CREATE INDEX ix_hazard_events_type_start ON core.hazard_events USING btree (hazard_type_id, start_at)
```

**pk_hazard_events**

```sql
CREATE UNIQUE INDEX pk_hazard_events ON core.hazard_events USING btree (id)
```

**uq_hazard_events_source**

```sql
CREATE UNIQUE INDEX uq_hazard_events_source ON core.hazard_events USING btree (source_release_id, source_record_id)
```


### triggers

Нет.
## core.hazard_geometries

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | — |
| hazard_id | bigint | True | — |
| geometry_key | text | True | — |
| source_release_id | bigint | True | — |
| geom | geometry(Geometry,4326) | True | — |
| geometry_method | text | True | — |
| geometry_parameters | jsonb | True | '{}'::jsonb |
| confidence | double precision | True | — |

### constraints

**ck_hazard_geometries_buffer**

```sql
CHECK (((geometry_method <> 'buffer'::text) OR
CASE
    WHEN (jsonb_typeof((geometry_parameters -> 'radius_m'::text)) = 'number'::text) THEN ((((geometry_parameters ->> 'radius_m'::text))::numeric > (0)::numeric) AND (geometrytype(geom) = 'MULTIPOLYGON'::text))
    ELSE false
END))
```

**ck_hazard_geometries_confidence**

```sql
CHECK (((confidence >= (0)::double precision) AND (confidence <= (1)::double precision)))
```

**ck_hazard_geometries_geom**

```sql
CHECK (((geometrytype(geom) = ANY (ARRAY['POINT'::text, 'MULTIPOINT'::text, 'LINESTRING'::text, 'POLYGON'::text, 'MULTIPOLYGON'::text])) AND (st_ndims(geom) = 2) AND (NOT st_isempty(geom)) AND st_isvalid(geom) AND (st_xmin(box3d(geom)) >= ('-180'::integer)::double precision) AND (st_xmax(box3d(geom)) <= (180)::double precision) AND (st_ymin(box3d(geom)) >= ('-90'::integer)::double precision) AND (st_ymax(box3d(geom)) <= (90)::double precision)))
```

**ck_hazard_geometries_key**

```sql
CHECK ((geometry_key ~ '[^[:space:]]'::text))
```

**ck_hazard_geometries_method**

```sql
CHECK ((geometry_method = ANY (ARRAY['source'::text, 'fixture'::text, 'buffer'::text, 'bbox'::text, 'source-geojson'::text, 'designated-area-centroid'::text, 'designated-area-centroids'::text])))
```

**ck_hazard_geometries_parameters**

```sql
CHECK ((jsonb_typeof(geometry_parameters) = 'object'::text))
```

**fk_hazard_geometries_event**

```sql
FOREIGN KEY (hazard_id) REFERENCES core.hazard_events(id) ON DELETE RESTRICT
```

**fk_hazard_geometries_release**

```sql
FOREIGN KEY (source_release_id) REFERENCES meta.dataset_releases(id) ON DELETE RESTRICT
```

**hazard_geometries_confidence_not_null**

```sql
NOT NULL confidence
```

**hazard_geometries_geom_not_null**

```sql
NOT NULL geom
```

**hazard_geometries_geometry_key_not_null**

```sql
NOT NULL geometry_key
```

**hazard_geometries_geometry_method_not_null**

```sql
NOT NULL geometry_method
```

**hazard_geometries_geometry_parameters_not_null**

```sql
NOT NULL geometry_parameters
```

**hazard_geometries_hazard_id_not_null**

```sql
NOT NULL hazard_id
```

**hazard_geometries_id_not_null**

```sql
NOT NULL id
```

**hazard_geometries_source_release_id_not_null**

```sql
NOT NULL source_release_id
```

**pk_hazard_geometries**

```sql
PRIMARY KEY (id)
```

**uq_hazard_geometries_key**

```sql
UNIQUE (hazard_id, geometry_key)
```


### indexes

**ix_hazard_geometries_geom**

```sql
CREATE INDEX ix_hazard_geometries_geom ON core.hazard_geometries USING gist (geom)
```

**ix_hazard_geometries_release**

```sql
CREATE INDEX ix_hazard_geometries_release ON core.hazard_geometries USING btree (source_release_id)
```

**pk_hazard_geometries**

```sql
CREATE UNIQUE INDEX pk_hazard_geometries ON core.hazard_geometries USING btree (id)
```

**uq_hazard_geometries_key**

```sql
CREATE UNIQUE INDEX uq_hazard_geometries_key ON core.hazard_geometries USING btree (hazard_id, geometry_key)
```


### triggers

Нет.
## core.hazard_types

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | — |
| code | text | True | — |
| name | text | True | — |

### constraints

**ck_hazard_types_code**

```sql
CHECK ((code ~ '^[a-z][a-z0-9_]*$'::text))
```

**ck_hazard_types_name**

```sql
CHECK ((name ~ '[^[:space:]]'::text))
```

**hazard_types_code_not_null**

```sql
NOT NULL code
```

**hazard_types_id_not_null**

```sql
NOT NULL id
```

**hazard_types_name_not_null**

```sql
NOT NULL name
```

**pk_hazard_types**

```sql
PRIMARY KEY (id)
```

**uq_hazard_types_code**

```sql
UNIQUE (code)
```


### indexes

**pk_hazard_types**

```sql
CREATE UNIQUE INDEX pk_hazard_types ON core.hazard_types USING btree (id)
```

**uq_hazard_types_code**

```sql
CREATE UNIQUE INDEX uq_hazard_types_code ON core.hazard_types USING btree (code)
```


### triggers

Нет.
## core.regions

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | nextval('core.regions_id_seq'::regclass) |
| country_id | bigint | True | — |
| coding_scheme | text | True | — |
| code | text | True | — |
| name | text | True | — |

### constraints

**ck_regions_code_nonblank**

```sql
CHECK ((btrim(code) <> ''::text))
```

**ck_regions_coding_scheme_nonblank**

```sql
CHECK ((btrim(coding_scheme) <> ''::text))
```

**ck_regions_name_nonblank**

```sql
CHECK ((btrim(name) <> ''::text))
```

**fk_regions_country_id_countries**

```sql
FOREIGN KEY (country_id) REFERENCES core.countries(id) ON DELETE RESTRICT
```

**pk_regions**

```sql
PRIMARY KEY (id)
```

**regions_code_not_null**

```sql
NOT NULL code
```

**regions_coding_scheme_not_null**

```sql
NOT NULL coding_scheme
```

**regions_country_id_not_null**

```sql
NOT NULL country_id
```

**regions_id_not_null**

```sql
NOT NULL id
```

**regions_name_not_null**

```sql
NOT NULL name
```

**uq_regions_country_scheme_code**

```sql
UNIQUE (country_id, coding_scheme, code)
```


### indexes

**pk_regions**

```sql
CREATE UNIQUE INDEX pk_regions ON core.regions USING btree (id)
```

**uq_regions_country_scheme_code**

```sql
CREATE UNIQUE INDEX uq_regions_country_scheme_code ON core.regions USING btree (country_id, coding_scheme, code)
```


### triggers

Нет.
## core.road_edges

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | — |
| network_release_id | bigint | True | — |
| graph_version | text | True | — |
| source_record_id | text | True | — |
| osm_way_id | bigint | False | — |
| from_node_id | bigint | True | — |
| to_node_id | bigint | True | — |
| road_class | text | True | — |
| length_m | double precision | True | — |
| geom | geometry(LineString,4326) | True | — |

### constraints

**ck_road_edges_geom**

```sql
CHECK (((NOT st_isempty(geom)) AND st_isvalid(geom) AND (st_xmin(box3d(geom)) >= ('-180'::integer)::double precision) AND (st_xmax(box3d(geom)) <= (180)::double precision) AND (st_ymin(box3d(geom)) >= ('-90'::integer)::double precision) AND (st_ymax(box3d(geom)) <= (90)::double precision)))
```

**ck_road_edges_length**

```sql
CHECK (((length_m > (0)::double precision) AND (length_m < 'Infinity'::double precision)))
```

**fk_road_edges_from**

```sql
FOREIGN KEY (from_node_id, network_release_id, graph_version) REFERENCES core.road_nodes(id, network_release_id, graph_version)
```

**fk_road_edges_to**

```sql
FOREIGN KEY (to_node_id, network_release_id, graph_version) REFERENCES core.road_nodes(id, network_release_id, graph_version)
```

**pk_road_edges**

```sql
PRIMARY KEY (id, network_release_id, graph_version)
```

**road_edges_from_node_id_not_null**

```sql
NOT NULL from_node_id
```

**road_edges_geom_not_null**

```sql
NOT NULL geom
```

**road_edges_graph_version_check**

```sql
CHECK ((graph_version ~ '[^[:space:]]'::text))
```

**road_edges_graph_version_not_null**

```sql
NOT NULL graph_version
```

**road_edges_id_not_null**

```sql
NOT NULL id
```

**road_edges_length_m_not_null**

```sql
NOT NULL length_m
```

**road_edges_network_release_id_fkey**

```sql
FOREIGN KEY (network_release_id) REFERENCES meta.dataset_releases(id) ON DELETE RESTRICT
```

**road_edges_network_release_id_not_null**

```sql
NOT NULL network_release_id
```

**road_edges_road_class_check**

```sql
CHECK ((road_class ~ '[^[:space:]]'::text))
```

**road_edges_road_class_not_null**

```sql
NOT NULL road_class
```

**road_edges_source_record_id_check**

```sql
CHECK ((source_record_id ~ '[^[:space:]]'::text))
```

**road_edges_source_record_id_not_null**

```sql
NOT NULL source_record_id
```

**road_edges_to_node_id_not_null**

```sql
NOT NULL to_node_id
```

**uq_road_edges_source**

```sql
UNIQUE (network_release_id, graph_version, source_record_id)
```


### indexes

**ix_road_edges_from**

```sql
CREATE INDEX ix_road_edges_from ON core.road_edges USING btree (from_node_id)
```

**ix_road_edges_geom**

```sql
CREATE INDEX ix_road_edges_geom ON core.road_edges USING gist (geom)
```

**ix_road_edges_to**

```sql
CREATE INDEX ix_road_edges_to ON core.road_edges USING btree (to_node_id)
```

**pk_road_edges**

```sql
CREATE UNIQUE INDEX pk_road_edges ON core.road_edges USING btree (id, network_release_id, graph_version)
```

**uq_road_edges_source**

```sql
CREATE UNIQUE INDEX uq_road_edges_source ON core.road_edges USING btree (network_release_id, graph_version, source_record_id)
```


### triggers

**od_edge_immutable**

```sql
CREATE TRIGGER od_edge_immutable BEFORE INSERT OR DELETE OR UPDATE ON core.road_edges FOR EACH ROW EXECUTE FUNCTION analytics.guard_graph_snapshot()
```

**od_no_truncate**

```sql
CREATE TRIGGER od_no_truncate BEFORE TRUNCATE ON core.road_edges FOR EACH STATEMENT EXECUTE FUNCTION analytics.reject_route_truncate()
```

## core.road_nodes

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | — |
| network_release_id | bigint | True | — |
| graph_version | text | True | — |
| source_record_id | text | True | — |
| geom | geometry(Point,4326) | True | — |

### constraints

**ck_road_nodes_geom**

```sql
CHECK (((NOT st_isempty(geom)) AND st_isvalid(geom) AND ((st_x(geom) >= ('-180'::integer)::double precision) AND (st_x(geom) <= (180)::double precision)) AND ((st_y(geom) >= ('-90'::integer)::double precision) AND (st_y(geom) <= (90)::double precision))))
```

**pk_road_nodes**

```sql
PRIMARY KEY (id, network_release_id, graph_version)
```

**road_nodes_geom_not_null**

```sql
NOT NULL geom
```

**road_nodes_graph_version_check**

```sql
CHECK ((graph_version ~ '[^[:space:]]'::text))
```

**road_nodes_graph_version_not_null**

```sql
NOT NULL graph_version
```

**road_nodes_id_not_null**

```sql
NOT NULL id
```

**road_nodes_network_release_id_fkey**

```sql
FOREIGN KEY (network_release_id) REFERENCES meta.dataset_releases(id) ON DELETE RESTRICT
```

**road_nodes_network_release_id_not_null**

```sql
NOT NULL network_release_id
```

**road_nodes_source_record_id_check**

```sql
CHECK ((source_record_id ~ '[^[:space:]]'::text))
```

**road_nodes_source_record_id_not_null**

```sql
NOT NULL source_record_id
```

**uq_road_nodes_source**

```sql
UNIQUE (network_release_id, graph_version, source_record_id)
```


### indexes

**ix_road_nodes_geom**

```sql
CREATE INDEX ix_road_nodes_geom ON core.road_nodes USING gist (geom)
```

**pk_road_nodes**

```sql
CREATE UNIQUE INDEX pk_road_nodes ON core.road_nodes USING btree (id, network_release_id, graph_version)
```

**uq_road_nodes_source**

```sql
CREATE UNIQUE INDEX uq_road_nodes_source ON core.road_nodes USING btree (network_release_id, graph_version, source_record_id)
```


### triggers

**od_no_truncate**

```sql
CREATE TRIGGER od_no_truncate BEFORE TRUNCATE ON core.road_nodes FOR EACH STATEMENT EXECUTE FUNCTION analytics.reject_route_truncate()
```

**od_node_immutable**

```sql
CREATE TRIGGER od_node_immutable BEFORE INSERT OR DELETE OR UPDATE ON core.road_nodes FOR EACH ROW EXECUTE FUNCTION analytics.guard_graph_snapshot()
```

## core.transport_modes

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | nextval('core.transport_modes_id_seq'::regclass) |
| code | text | True | — |
| name | text | True | — |

### constraints

**ck_transport_modes_code_nonblank**

```sql
CHECK ((btrim(code) <> ''::text))
```

**ck_transport_modes_name_nonblank**

```sql
CHECK ((btrim(name) <> ''::text))
```

**pk_transport_modes**

```sql
PRIMARY KEY (id)
```

**transport_modes_code_not_null**

```sql
NOT NULL code
```

**transport_modes_id_not_null**

```sql
NOT NULL id
```

**transport_modes_name_not_null**

```sql
NOT NULL name
```

**uq_transport_modes_code**

```sql
UNIQUE (code)
```


### indexes

**pk_transport_modes**

```sql
CREATE UNIQUE INDEX pk_transport_modes ON core.transport_modes USING btree (id)
```

**uq_transport_modes_code**

```sql
CREATE UNIQUE INDEX uq_transport_modes_code ON core.transport_modes USING btree (code)
```


### triggers

Нет.
## core.zone_connectors

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | — |
| zone_id | bigint | True | — |
| network_release_id | bigint | True | — |
| graph_version | text | True | — |
| road_node_id | bigint | False | — |
| method | text | True | — |
| connector_distance_m | double precision | False | — |
| status | text | True | — |
| validated | boolean | True | false |
| reason | text | False | — |

### constraints

**ck_zone_connectors_state**

```sql
CHECK ((((status = 'resolved'::text) AND (road_node_id IS NOT NULL) AND (connector_distance_m IS NOT NULL) AND (connector_distance_m >= (0)::double precision) AND (connector_distance_m < 'Infinity'::double precision)) OR ((status = 'unresolved'::text) AND (road_node_id IS NULL) AND (connector_distance_m IS NULL) AND (NOT validated) AND (reason IS NOT NULL) AND (reason ~ '[^[:space:]]'::text))))
```

**fk_zone_connectors_node**

```sql
FOREIGN KEY (road_node_id, network_release_id, graph_version) REFERENCES core.road_nodes(id, network_release_id, graph_version)
```

**uq_zone_connectors_assignment**

```sql
UNIQUE (id, zone_id, network_release_id, graph_version)
```

**uq_zone_connectors_zone_graph**

```sql
UNIQUE (zone_id, network_release_id, graph_version)
```

**zone_connectors_graph_version_check**

```sql
CHECK ((graph_version ~ '[^[:space:]]'::text))
```

**zone_connectors_graph_version_not_null**

```sql
NOT NULL graph_version
```

**zone_connectors_id_not_null**

```sql
NOT NULL id
```

**zone_connectors_method_check**

```sql
CHECK ((method = ANY (ARRAY['point_on_surface_nearest'::text, 'manual'::text])))
```

**zone_connectors_method_not_null**

```sql
NOT NULL method
```

**zone_connectors_network_release_id_fkey**

```sql
FOREIGN KEY (network_release_id) REFERENCES meta.dataset_releases(id) ON DELETE RESTRICT
```

**zone_connectors_network_release_id_not_null**

```sql
NOT NULL network_release_id
```

**zone_connectors_pkey**

```sql
PRIMARY KEY (id)
```

**zone_connectors_status_check**

```sql
CHECK ((status = ANY (ARRAY['resolved'::text, 'unresolved'::text])))
```

**zone_connectors_status_not_null**

```sql
NOT NULL status
```

**zone_connectors_validated_not_null**

```sql
NOT NULL validated
```

**zone_connectors_zone_id_fkey**

```sql
FOREIGN KEY (zone_id) REFERENCES core.freight_zones(id) ON DELETE CASCADE
```

**zone_connectors_zone_id_not_null**

```sql
NOT NULL zone_id
```


### indexes

**ix_zone_connectors_network**

```sql
CREATE INDEX ix_zone_connectors_network ON core.zone_connectors USING btree (network_release_id, graph_version)
```

**ix_zone_connectors_node**

```sql
CREATE INDEX ix_zone_connectors_node ON core.zone_connectors USING btree (road_node_id)
```

**uq_zone_connectors_assignment**

```sql
CREATE UNIQUE INDEX uq_zone_connectors_assignment ON core.zone_connectors USING btree (id, zone_id, network_release_id, graph_version)
```

**uq_zone_connectors_zone_graph**

```sql
CREATE UNIQUE INDEX uq_zone_connectors_zone_graph ON core.zone_connectors USING btree (zone_id, network_release_id, graph_version)
```

**zone_connectors_pkey**

```sql
CREATE UNIQUE INDEX zone_connectors_pkey ON core.zone_connectors USING btree (id)
```


### triggers

**od_connector_immutable**

```sql
CREATE TRIGGER od_connector_immutable BEFORE INSERT OR DELETE OR UPDATE ON core.zone_connectors FOR EACH ROW EXECUTE FUNCTION analytics.guard_graph_snapshot()
```

**od_no_truncate**

```sql
CREATE TRIGGER od_no_truncate BEFORE TRUNCATE ON core.zone_connectors FOR EACH STATEMENT EXECUTE FUNCTION analytics.reject_route_truncate()
```

## meta.data_sources

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | nextval('meta.data_sources_id_seq'::regclass) |
| code | text | True | — |
| name | text | True | — |
| description | text | False | — |
| created_at | timestamp with time zone | True | now() |

### constraints

**ck_data_sources_code_lower**

```sql
CHECK ((code = lower(code)))
```

**ck_data_sources_code_nonblank**

```sql
CHECK ((btrim(code) <> ''::text))
```

**ck_data_sources_name_nonblank**

```sql
CHECK ((btrim(name) <> ''::text))
```

**data_sources_code_not_null**

```sql
NOT NULL code
```

**data_sources_created_at_not_null**

```sql
NOT NULL created_at
```

**data_sources_id_not_null**

```sql
NOT NULL id
```

**data_sources_name_not_null**

```sql
NOT NULL name
```

**pk_data_sources**

```sql
PRIMARY KEY (id)
```

**uq_data_sources_code**

```sql
UNIQUE (code)
```


### indexes

**pk_data_sources**

```sql
CREATE UNIQUE INDEX pk_data_sources ON meta.data_sources USING btree (id)
```

**uq_data_sources_code**

```sql
CREATE UNIQUE INDEX uq_data_sources_code ON meta.data_sources USING btree (code)
```


### triggers

Нет.
## meta.dataset_releases

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| id | bigint | True | nextval('meta.dataset_releases_id_seq'::regclass) |
| source_id | bigint | True | — |
| provenance_kind | text | True | — |
| upstream_version | text | True | — |
| synthetic_key | text | False | — |
| retrieved_at | timestamp with time zone | False | — |
| source_url | text | False | — |
| sha256 | text | False | — |
| file_size | bigint | False | — |
| spatial_scope | text | True | — |
| temporal_scope | text | True | — |
| schema_version | text | True | — |

### constraints

**ck_dataset_releases_artifact_pair**

```sql
CHECK ((((sha256 IS NULL) AND (file_size IS NULL)) OR ((sha256 IS NOT NULL) AND (file_size IS NOT NULL))))
```

**ck_dataset_releases_external_provenance**

```sql
CHECK (((provenance_kind <> 'external'::text) OR ((synthetic_key IS NULL) AND (retrieved_at IS NOT NULL) AND (source_url IS NOT NULL) AND (btrim(source_url) <> ''::text) AND (sha256 IS NOT NULL) AND (file_size IS NOT NULL))))
```

**ck_dataset_releases_file_size**

```sql
CHECK (((file_size IS NULL) OR (file_size >= 0)))
```

**ck_dataset_releases_kind**

```sql
CHECK ((provenance_kind = ANY (ARRAY['external'::text, 'synthetic'::text])))
```

**ck_dataset_releases_schema_nonblank**

```sql
CHECK ((btrim(schema_version) <> ''::text))
```

**ck_dataset_releases_sha256**

```sql
CHECK (((sha256 IS NULL) OR (sha256 ~ '^[0-9a-f]{64}$'::text)))
```

**ck_dataset_releases_spatial_nonblank**

```sql
CHECK ((btrim(spatial_scope) <> ''::text))
```

**ck_dataset_releases_synthetic_key**

```sql
CHECK (((provenance_kind <> 'synthetic'::text) OR ((synthetic_key IS NOT NULL) AND (btrim(synthetic_key) <> ''::text))))
```

**ck_dataset_releases_temporal_nonblank**

```sql
CHECK ((btrim(temporal_scope) <> ''::text))
```

**ck_dataset_releases_upstream_nonblank**

```sql
CHECK ((btrim(upstream_version) <> ''::text))
```

**dataset_releases_id_not_null**

```sql
NOT NULL id
```

**dataset_releases_provenance_kind_not_null**

```sql
NOT NULL provenance_kind
```

**dataset_releases_schema_version_not_null**

```sql
NOT NULL schema_version
```

**dataset_releases_source_id_not_null**

```sql
NOT NULL source_id
```

**dataset_releases_spatial_scope_not_null**

```sql
NOT NULL spatial_scope
```

**dataset_releases_temporal_scope_not_null**

```sql
NOT NULL temporal_scope
```

**dataset_releases_upstream_version_not_null**

```sql
NOT NULL upstream_version
```

**fk_dataset_releases_source_id_data_sources**

```sql
FOREIGN KEY (source_id) REFERENCES meta.data_sources(id) ON DELETE RESTRICT
```

**pk_dataset_releases**

```sql
PRIMARY KEY (id)
```

**uq_dataset_releases_identity**

```sql
UNIQUE (source_id, provenance_kind, upstream_version, synthetic_key)
```


### indexes

**pk_dataset_releases**

```sql
CREATE UNIQUE INDEX pk_dataset_releases ON meta.dataset_releases USING btree (id)
```

**uq_dataset_releases_external_artifact**

```sql
CREATE UNIQUE INDEX uq_dataset_releases_external_artifact ON meta.dataset_releases USING btree (source_id, upstream_version, sha256) WHERE (provenance_kind = 'external'::text)
```

**uq_dataset_releases_identity**

```sql
CREATE UNIQUE INDEX uq_dataset_releases_identity ON meta.dataset_releases USING btree (source_id, provenance_kind, upstream_version, synthetic_key)
```

**uq_dataset_releases_synthetic_key**

```sql
CREATE UNIQUE INDEX uq_dataset_releases_synthetic_key ON meta.dataset_releases USING btree (source_id, synthetic_key) WHERE (provenance_kind = 'synthetic'::text)
```


### triggers

Нет.
## ml.model_runs

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| model_version | text | True | — |
| dataset_sha256 | text | True | — |
| split_manifest | jsonb | True | — |
| metrics | jsonb | True | — |
| created_at | timestamp with time zone | True | now() |

### constraints

**model_runs_created_at_not_null**

```sql
NOT NULL created_at
```

**model_runs_dataset_sha256_check**

```sql
CHECK ((dataset_sha256 ~ '^[0-9a-f]{64}$'::text))
```

**model_runs_dataset_sha256_not_null**

```sql
NOT NULL dataset_sha256
```

**model_runs_metrics_not_null**

```sql
NOT NULL metrics
```

**model_runs_model_version_fkey**

```sql
FOREIGN KEY (model_version) REFERENCES ml.models(model_version) ON DELETE RESTRICT
```

**model_runs_model_version_not_null**

```sql
NOT NULL model_version
```

**model_runs_pkey**

```sql
PRIMARY KEY (model_version)
```

**model_runs_split_manifest_not_null**

```sql
NOT NULL split_manifest
```


### indexes

**model_runs_pkey**

```sql
CREATE UNIQUE INDEX model_runs_pkey ON ml.model_runs USING btree (model_version)
```


### triggers

**model_runs_immutable**

```sql
CREATE TRIGGER model_runs_immutable BEFORE DELETE OR UPDATE ON ml.model_runs FOR EACH ROW EXECUTE FUNCTION ml.reject_registry_mutation()
```

## ml.models

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| model_version | text | True | — |
| model_name | text | True | — |
| feature_schema_version | text | True | — |
| artifact_sha256 | text | True | — |
| artifact_uri | text | True | — |
| calibration_version | text | False | — |
| decision_threshold | double precision | False | — |
| metadata | jsonb | True | — |
| created_at | timestamp with time zone | True | now() |

### constraints

**models_artifact_sha256_check**

```sql
CHECK ((artifact_sha256 ~ '^[0-9a-f]{64}$'::text))
```

**models_artifact_sha256_not_null**

```sql
NOT NULL artifact_sha256
```

**models_artifact_uri_not_null**

```sql
NOT NULL artifact_uri
```

**models_created_at_not_null**

```sql
NOT NULL created_at
```

**models_decision_threshold_check**

```sql
CHECK (((decision_threshold >= (0)::double precision) AND (decision_threshold <= (1)::double precision)))
```

**models_feature_schema_version_not_null**

```sql
NOT NULL feature_schema_version
```

**models_metadata_not_null**

```sql
NOT NULL metadata
```

**models_model_name_not_null**

```sql
NOT NULL model_name
```

**models_model_version_not_null**

```sql
NOT NULL model_version
```

**models_pkey**

```sql
PRIMARY KEY (model_version)
```


### indexes

**models_pkey**

```sql
CREATE UNIQUE INDEX models_pkey ON ml.models USING btree (model_version)
```


### triggers

**models_immutable**

```sql
CREATE TRIGGER models_immutable BEFORE DELETE OR UPDATE ON ml.models FOR EACH ROW EXECUTE FUNCTION ml.reject_registry_mutation()
```

## ml.prediction_batches

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| batch_fingerprint | text | True | — |
| model_version | text | True | — |
| data_pack | text | True | — |
| graph_version | text | True | — |
| hazard_id | text | True | — |
| impact_version | text | True | — |
| feature_schema_version | text | True | — |
| predicted_at | timestamp with time zone | True | — |
| created_at | timestamp with time zone | True | now() |

### constraints

**prediction_batches_batch_fingerprint_check**

```sql
CHECK ((batch_fingerprint ~ '^[0-9a-f]{64}$'::text))
```

**prediction_batches_batch_fingerprint_not_null**

```sql
NOT NULL batch_fingerprint
```

**prediction_batches_created_at_not_null**

```sql
NOT NULL created_at
```

**prediction_batches_data_pack_not_null**

```sql
NOT NULL data_pack
```

**prediction_batches_feature_schema_version_not_null**

```sql
NOT NULL feature_schema_version
```

**prediction_batches_graph_version_not_null**

```sql
NOT NULL graph_version
```

**prediction_batches_hazard_id_not_null**

```sql
NOT NULL hazard_id
```

**prediction_batches_impact_version_not_null**

```sql
NOT NULL impact_version
```

**prediction_batches_model_version_fkey**

```sql
FOREIGN KEY (model_version) REFERENCES ml.models(model_version) ON DELETE RESTRICT
```

**prediction_batches_model_version_not_null**

```sql
NOT NULL model_version
```

**prediction_batches_pkey**

```sql
PRIMARY KEY (batch_fingerprint)
```

**prediction_batches_predicted_at_not_null**

```sql
NOT NULL predicted_at
```


### indexes

**prediction_batches_pkey**

```sql
CREATE UNIQUE INDEX prediction_batches_pkey ON ml.prediction_batches USING btree (batch_fingerprint)
```


### triggers

**batches_immutable**

```sql
CREATE TRIGGER batches_immutable BEFORE DELETE OR UPDATE ON ml.prediction_batches FOR EACH ROW EXECUTE FUNCTION ml.reject_registry_mutation()
```

## ml.prediction_explanations

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| batch_fingerprint | text | True | — |
| edge_id | bigint | True | — |
| rank | integer | True | — |
| feature | text | True | — |
| feature_value | double precision | True | — |
| contribution | double precision | True | — |
| base_value | double precision | True | — |
| method | text | True | — |
| output_scale | text | True | — |

### constraints

**prediction_explanations_base_value_not_null**

```sql
NOT NULL base_value
```

**prediction_explanations_batch_fingerprint_edge_id_fkey**

```sql
FOREIGN KEY (batch_fingerprint, edge_id) REFERENCES ml.risk_predictions(batch_fingerprint, edge_id) ON DELETE RESTRICT
```

**prediction_explanations_batch_fingerprint_not_null**

```sql
NOT NULL batch_fingerprint
```

**prediction_explanations_contribution_not_null**

```sql
NOT NULL contribution
```

**prediction_explanations_edge_id_not_null**

```sql
NOT NULL edge_id
```

**prediction_explanations_feature_not_null**

```sql
NOT NULL feature
```

**prediction_explanations_feature_value_not_null**

```sql
NOT NULL feature_value
```

**prediction_explanations_method_not_null**

```sql
NOT NULL method
```

**prediction_explanations_output_scale_not_null**

```sql
NOT NULL output_scale
```

**prediction_explanations_pkey**

```sql
PRIMARY KEY (batch_fingerprint, edge_id, rank)
```

**prediction_explanations_rank_check**

```sql
CHECK ((rank >= 0))
```

**prediction_explanations_rank_not_null**

```sql
NOT NULL rank
```


### indexes

**prediction_explanations_pkey**

```sql
CREATE UNIQUE INDEX prediction_explanations_pkey ON ml.prediction_explanations USING btree (batch_fingerprint, edge_id, rank)
```


### triggers

**explanations_immutable**

```sql
CREATE TRIGGER explanations_immutable BEFORE DELETE OR UPDATE ON ml.prediction_explanations FOR EACH ROW EXECUTE FUNCTION ml.reject_registry_mutation()
```

## ml.risk_predictions

Тип: `r` (r — table, m — materialized view, v — view).

| Поле | SQL type | NOT NULL | Default |
|---|---|---|---|
| batch_fingerprint | text | True | — |
| edge_id | bigint | True | — |
| probability | double precision | True | — |
| network_release_id | bigint | True | — |
| source_release_ids | bigint[] | True | — |
| feature_cutoff_at | timestamp with time zone | True | — |

### constraints

**risk_predictions_batch_fingerprint_fkey**

```sql
FOREIGN KEY (batch_fingerprint) REFERENCES ml.prediction_batches(batch_fingerprint) ON DELETE RESTRICT
```

**risk_predictions_batch_fingerprint_not_null**

```sql
NOT NULL batch_fingerprint
```

**risk_predictions_edge_id_not_null**

```sql
NOT NULL edge_id
```

**risk_predictions_feature_cutoff_at_not_null**

```sql
NOT NULL feature_cutoff_at
```

**risk_predictions_network_release_id_not_null**

```sql
NOT NULL network_release_id
```

**risk_predictions_pkey**

```sql
PRIMARY KEY (batch_fingerprint, edge_id)
```

**risk_predictions_probability_check**

```sql
CHECK (((probability >= (0)::double precision) AND (probability <= (1)::double precision) AND (probability < 'Infinity'::double precision)))
```

**risk_predictions_probability_not_null**

```sql
NOT NULL probability
```

**risk_predictions_source_release_ids_not_null**

```sql
NOT NULL source_release_ids
```


### indexes

**risk_predictions_pkey**

```sql
CREATE UNIQUE INDEX risk_predictions_pkey ON ml.risk_predictions USING btree (batch_fingerprint, edge_id)
```


### triggers

**predictions_immutable**

```sql
CREATE TRIGGER predictions_immutable BEFORE DELETE OR UPDATE ON ml.risk_predictions FOR EACH ROW EXECUTE FUNCTION ml.reject_registry_mutation()
```


## Functions

- `analytics.affected_roads(p_hazard_id bigint, p_network_release_id bigint, p_graph_version text, p_method text, p_buffer_m double precision)` → `TABLE(edge_id bigint, road_name text, full_edge_length_m double precision, distance_m double precision)`
- `analytics.check_od_route()` → `trigger`
- `analytics.freight_exposure(p_run_id bigint, p_freight_release_id bigint, p_assignment_version text, p_period_start date, p_period_end date)` → `TABLE(commodity_id bigint, commodity text, total_flows bigint, assigned_flows bigint, exposed_flows bigint, total_tonnage numeric, exposed_tonnage numeric)`
- `analytics.guard_assignment()` → `trigger`
- `analytics.guard_assignment_edges()` → `trigger`
- `analytics.guard_graph_snapshot()` → `trigger`
- `analytics.guard_snapshot_registry()` → `trigger`
- `analytics.protect_route_inputs()` → `trigger`
- `analytics.refresh_impacts(p_hazard_id bigint, p_network_release_id bigint, p_graph_version text, p_impact_version text, p_method text, p_buffer_m double precision)` → `bigint`
- `analytics.reject_late_scenario_override()` → `trigger`
- `analytics.reject_route_truncate()` → `trigger`
- `analytics.reject_scenario_mutation()` → `trigger`
- `analytics.validate_od_route(p_id bigint)` → `void`
- `ml.reject_registry_mutation()` → `trigger`
