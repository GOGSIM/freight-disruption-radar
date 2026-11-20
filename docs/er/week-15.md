# ER установленной схемы — Week 15

Сгенерировано из FK мигрированной БД; составные ключи и типы полей раскрыты в [словаре](../../database/docs/week-15-data-dictionary.md). PK/FK обозначают участие в ключе; параметры SQL type даны в словаре. Связи показывают FK, а не связи по JSON или логические joins. Материализованное представление не имеет FK; его SQL приведён в словаре.

```mermaid
erDiagram
    analytics_hazard_road_impacts {
        bigint run_id PK,FK
        bigint edge_id PK,FK
        bigint network_release_id FK
        text graph_version FK
        double_precision full_edge_length_m
        double_precision distance_m
    }
    core_road_edges ||..o{ analytics_hazard_road_impacts : "hazard_road_impacts_edge_id_network_release_id_graph_versi_fkey"
    analytics_impact_runs ||..o{ analytics_hazard_road_impacts : "hazard_road_impacts_run_id_network_release_id_graph_versio_fkey"
    analytics_impact_runs {
        bigint id PK
        bigint hazard_id FK
        bigint network_release_id FK
        text graph_version
        text impact_version
        text method
        double_precision buffer_m
        timestamp_with_time_zone computed_at
    }
    core_hazard_events ||..o{ analytics_impact_runs : "impact_runs_hazard_id_fkey"
    meta_dataset_releases ||..o{ analytics_impact_runs : "impact_runs_network_release_id_fkey"
    analytics_mv_edge_freight_load {
        bigint edge_id
        bigint network_release_id
        text graph_version
        text assignment_version
        bigint freight_release_id
        date period_start
        date period_end
        bigint commodity_id
        bigint flow_count
        numeric tonnage
    }
    analytics_od_route_assignments {
        bigint id PK
        bigint origin_zone_id FK
        bigint destination_zone_id FK
        bigint network_release_id FK
        text graph_version FK
        bigint origin_connector_id FK
        bigint destination_connector_id FK
        text assignment_version
        text status
        double_precision distance_m
        timestamp_with_time_zone computed_at
        xid8 created_xid
    }
    core_zone_connectors ||..o{ analytics_od_route_assignments : "od_route_assignments_destination_connector_id_destination__fkey"
    core_freight_zones ||..o{ analytics_od_route_assignments : "od_route_assignments_destination_zone_id_fkey"
    meta_dataset_releases ||..o{ analytics_od_route_assignments : "od_route_assignments_network_release_id_fkey"
    core_zone_connectors ||..o{ analytics_od_route_assignments : "od_route_assignments_origin_connector_id_origin_zone_id_ne_fkey"
    core_freight_zones ||..o{ analytics_od_route_assignments : "od_route_assignments_origin_zone_id_fkey"
    analytics_od_route_edges {
        bigint assignment_id PK,FK
        integer sequence_no PK
        bigint edge_id FK
        bigint network_release_id FK
        text graph_version FK
    }
    analytics_od_route_assignments ||..o{ analytics_od_route_edges : "od_route_edges_assignment_id_network_release_id_graph_vers_fkey"
    core_road_edges ||..o{ analytics_od_route_edges : "od_route_edges_edge_id_network_release_id_graph_version_fkey"
    analytics_route_graph_snapshots {
        bigint network_release_id PK,FK
        text graph_version PK
        boolean sealed
    }
    meta_dataset_releases ||..o{ analytics_route_graph_snapshots : "route_graph_snapshots_network_release_id_fkey"
    analytics_scenario_edge_overrides {
        uuid scenario_id PK,FK
        bigint edge_id PK
        boolean blocked
        double_precision risk_override
    }
    analytics_scenarios ||..o{ analytics_scenario_edge_overrides : "scenario_edge_overrides_scenario_id_fkey"
    analytics_scenario_results {
        uuid id PK
        uuid scenario_id FK
        text status
        text graph_version
        text risk_version
        jsonb request
        jsonb response
        timestamp_with_time_zone created_at
    }
    analytics_scenarios ||..o{ analytics_scenario_results : "scenario_results_scenario_id_fkey"
    analytics_scenarios {
        uuid id PK
        text name
        text data_pack
        text graph_version
        bigint network_release_id
        boolean published
        timestamp_with_time_zone created_at
    }
    core_commodities {
        bigint id PK
        text code
        text name
        text description
    }
    core_commodity_mappings {
        bigint id PK
        bigint source_release_id FK
        text coding_scheme
        text source_code
        bigint commodity_id FK
    }
    core_commodities ||..o{ core_commodity_mappings : "commodity_mappings_commodity_id_fkey"
    meta_dataset_releases ||..o{ core_commodity_mappings : "commodity_mappings_source_release_id_fkey"
    core_countries {
        bigint id PK
        text code
        text name
    }
    core_freight_flows {
        bigint id PK
        bigint source_release_id FK
        text source_record_id
        bigint origin_zone_id FK
        bigint destination_zone_id FK
        bigint commodity_id FK
        bigint transport_mode_id FK
        date period_start
        date period_end
        numeric tonnage
        numeric monetary_value
        text currency_code
        text price_basis
    }
    core_commodities ||..o{ core_freight_flows : "freight_flows_commodity_id_fkey"
    core_freight_zones ||..o{ core_freight_flows : "freight_flows_destination_zone_id_fkey"
    core_freight_zones ||..o{ core_freight_flows : "freight_flows_origin_zone_id_fkey"
    meta_dataset_releases ||..o{ core_freight_flows : "freight_flows_source_release_id_fkey"
    core_transport_modes ||..o{ core_freight_flows : "freight_flows_transport_mode_id_fkey"
    core_freight_zones {
        bigint id PK
        bigint source_release_id FK
        text source_record_id
        text name
        geometry geom
    }
    meta_dataset_releases ||..o{ core_freight_zones : "freight_zones_source_release_id_fkey"
    core_hazard_events {
        bigint id PK
        bigint source_release_id FK
        text source_record_id
        bigint hazard_type_id FK
        timestamp_with_time_zone start_at
        timestamp_with_time_zone end_at
        double_precision severity
    }
    meta_dataset_releases ||..o{ core_hazard_events : "fk_hazard_events_release"
    core_hazard_types ||..o{ core_hazard_events : "fk_hazard_events_type"
    core_hazard_geometries {
        bigint id PK
        bigint hazard_id FK
        text geometry_key
        bigint source_release_id FK
        geometry geom
        text geometry_method
        jsonb geometry_parameters
        double_precision confidence
    }
    core_hazard_events ||..o{ core_hazard_geometries : "fk_hazard_geometries_event"
    meta_dataset_releases ||..o{ core_hazard_geometries : "fk_hazard_geometries_release"
    core_hazard_types {
        bigint id PK
        text code
        text name
    }
    core_regions {
        bigint id PK
        bigint country_id FK
        text coding_scheme
        text code
        text name
    }
    core_countries ||..o{ core_regions : "fk_regions_country_id_countries"
    core_road_edges {
        bigint id PK
        bigint network_release_id PK,FK
        text graph_version PK,FK
        text source_record_id
        bigint osm_way_id
        bigint from_node_id FK
        bigint to_node_id FK
        text road_class
        double_precision length_m
        geometry geom
    }
    core_road_nodes ||..o{ core_road_edges : "fk_road_edges_from"
    core_road_nodes ||..o{ core_road_edges : "fk_road_edges_to"
    meta_dataset_releases ||..o{ core_road_edges : "road_edges_network_release_id_fkey"
    core_road_nodes {
        bigint id PK
        bigint network_release_id PK,FK
        text graph_version PK
        text source_record_id
        geometry geom
    }
    meta_dataset_releases ||..o{ core_road_nodes : "road_nodes_network_release_id_fkey"
    core_transport_modes {
        bigint id PK
        text code
        text name
    }
    core_zone_connectors {
        bigint id PK
        bigint zone_id FK
        bigint network_release_id FK
        text graph_version FK
        bigint road_node_id FK
        text method
        double_precision connector_distance_m
        text status
        boolean validated
        text reason
    }
    core_road_nodes |o..o{ core_zone_connectors : "fk_zone_connectors_node"
    meta_dataset_releases ||..o{ core_zone_connectors : "zone_connectors_network_release_id_fkey"
    core_freight_zones ||..o{ core_zone_connectors : "zone_connectors_zone_id_fkey"
    meta_data_sources {
        bigint id PK
        text code
        text name
        text description
        timestamp_with_time_zone created_at
    }
    meta_dataset_releases {
        bigint id PK
        bigint source_id FK
        text provenance_kind
        text upstream_version
        text synthetic_key
        timestamp_with_time_zone retrieved_at
        text source_url
        text sha256
        bigint file_size
        text spatial_scope
        text temporal_scope
        text schema_version
    }
    meta_data_sources ||..o{ meta_dataset_releases : "fk_dataset_releases_source_id_data_sources"
    ml_model_runs {
        text model_version PK,FK
        text dataset_sha256
        jsonb split_manifest
        jsonb metrics
        timestamp_with_time_zone created_at
    }
    ml_models ||..o| ml_model_runs : "model_runs_model_version_fkey"
    ml_models {
        text model_version PK
        text model_name
        text feature_schema_version
        text artifact_sha256
        text artifact_uri
        text calibration_version
        double_precision decision_threshold
        jsonb metadata
        timestamp_with_time_zone created_at
    }
    ml_prediction_batches {
        text batch_fingerprint PK
        text model_version FK
        text data_pack
        text graph_version
        text hazard_id
        text impact_version
        text feature_schema_version
        timestamp_with_time_zone predicted_at
        timestamp_with_time_zone created_at
    }
    ml_models ||..o{ ml_prediction_batches : "prediction_batches_model_version_fkey"
    ml_prediction_explanations {
        text batch_fingerprint PK,FK
        bigint edge_id PK,FK
        integer rank PK
        text feature
        double_precision feature_value
        double_precision contribution
        double_precision base_value
        text method
        text output_scale
    }
    ml_risk_predictions ||..o{ ml_prediction_explanations : "prediction_explanations_batch_fingerprint_edge_id_fkey"
    ml_risk_predictions {
        text batch_fingerprint PK,FK
        bigint edge_id PK
        double_precision probability
        bigint network_release_id
        bigint_array source_release_ids
        timestamp_with_time_zone feature_cutoff_at
    }
    ml_prediction_batches ||..o{ ml_risk_predictions : "risk_predictions_batch_fingerprint_fkey"
```
