# ER v0 — модель данных W1

Актуальная мигрированная модель: [ER Week 15](week-15.md),
[словарь SQL types, constraints, indexes и triggers](../../database/docs/week-15-data-dictionary.md).
Ниже сохранён исторический проект W1; он не описывает текущую установленную схему.

Статус: proposed; review участника №3 и routing-связей участника №2.
[Словарь данных](../../database/docs/domain-model.md) — описание правил;
[Mermaid-исходник](er-v0.mmd) — синхронная копия блока ниже.

Это проработанное ядро W1 из 19 таблиц: происхождение данных, справочники,
O-D потоки, граф, коннекторы, события и назначения маршрутов.
Поздние сущности перечислены отдельно в [карте развития](../../database/docs/domain-roadmap.md).

## Диаграмма

```mermaid
erDiagram
    meta_data_sources ||--o{ meta_dataset_releases : has
    core_countries ||--o{ core_regions : contains

    meta_data_sources {
        bigint id PK
        text code UK
        text name
        text description "nullable"
        timestamptz created_at
    }
    meta_dataset_releases {
        bigint id PK
        bigint source_id FK
        text provenance_kind
        text upstream_version
        text synthetic_key "required for synthetic"
        timestamptz retrieved_at "nullable for synthetic"
        text source_url "nullable for synthetic"
        text sha256 "nullable for synthetic"
        bigint file_size "nullable for synthetic"
        text spatial_scope
        text temporal_scope
        text schema_version
    }
    core_countries {
        bigint id PK
        text code UK
        text name
    }
    core_regions {
        bigint id PK
        bigint country_id FK "composite unique part 1"
        text coding_scheme "composite unique part 2"
        text code "composite unique part 3"
        text name
    }
    core_commodities {
        bigint id PK
        text code UK
        text name
        text description "nullable"
    }
    meta_ingestion_runs {
        bigint id PK
        bigint release_id FK
        text status
        timestamptz started_at "nullable"
        timestamptz finished_at "nullable"
        text error_message "nullable"
    }
    meta_dataset_releases ||--o{ meta_ingestion_runs : release_id
    core_transport_modes {
        bigint id PK
        text code
        text name
    }
    core_freight_zones {
        bigint id PK
        bigint source_release_id FK
        text source_record_id
        text name
        geometry geom
    }
    meta_dataset_releases ||--o{ core_freight_zones : source_release_id
    core_commodity_mappings {
        bigint id PK
        bigint source_release_id FK
        text coding_scheme
        text source_code
        bigint commodity_id FK
    }
    meta_dataset_releases ||--o{ core_commodity_mappings : source_release_id
    core_commodities ||--o{ core_commodity_mappings : commodity_id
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
        numeric monetary_value "nullable"
        text currency_code "nullable"
        text price_basis "nullable"
    }
    meta_dataset_releases ||--o{ core_freight_flows : source_release_id
    core_freight_zones ||--o{ core_freight_flows : origin_zone_id
    core_freight_zones ||--o{ core_freight_flows : destination_zone_id
    core_commodities ||--o{ core_freight_flows : commodity_id
    core_transport_modes ||--o{ core_freight_flows : transport_mode_id
    core_road_nodes {
        bigint id PK
        bigint network_release_id FK
        text graph_version
        text source_record_id
        geometry geom
    }
    meta_dataset_releases ||--o{ core_road_nodes : network_release_id
    core_road_edges {
        bigint id PK
        bigint network_release_id FK
        text graph_version
        text source_record_id
        bigint from_node_id FK
        bigint to_node_id FK
        text road_class
        double_precision length_m
        geometry geom
    }
    meta_dataset_releases ||--o{ core_road_edges : network_release_id
    core_road_nodes ||--o{ core_road_edges : from_node_id
    core_road_nodes ||--o{ core_road_edges : to_node_id
    core_zone_connectors {
        bigint id PK
        bigint zone_id FK
        bigint network_release_id FK
        text graph_version
        bigint road_node_id FK "nullable"
        bigint source_release_id FK
        text method
        double_precision connector_distance_m "nullable"
        text status
        boolean validated
        text reason "nullable"
    }
    core_freight_zones ||--o{ core_zone_connectors : zone_id
    meta_dataset_releases ||--o{ core_zone_connectors : network_release_id
    core_road_nodes |o--o{ core_zone_connectors : road_node_id
    meta_dataset_releases ||--o{ core_zone_connectors : source_release_id
    core_hazard_types {
        bigint id PK
        text code UK
        text name
    }
    core_hazard_events {
        bigint id PK
        bigint source_release_id FK
        text source_record_id
        bigint hazard_type_id FK
        timestamptz start_at
        timestamptz end_at "nullable"
        double_precision severity "nullable"
    }
    meta_dataset_releases ||--o{ core_hazard_events : source_release_id
    core_hazard_types ||--o{ core_hazard_events : hazard_type_id
    core_hazard_geometries {
        bigint id PK
        bigint hazard_id FK
        bigint source_release_id FK
        text geometry_key
        geometry geom
        text geometry_method
        jsonb geometry_parameters
        double_precision confidence
    }
    core_hazard_events ||--o{ core_hazard_geometries : hazard_id
    meta_dataset_releases ||--o{ core_hazard_geometries : source_release_id
    analytics_od_route_assignments {
        bigint id PK
        bigint origin_zone_id FK
        bigint destination_zone_id FK
        bigint network_release_id FK
        text graph_version
        bigint origin_connector_id FK
        bigint destination_connector_id FK
        text assignment_version
        text status
        double_precision distance_m "nullable"
        timestamptz computed_at
    }
    core_freight_zones ||--o{ analytics_od_route_assignments : origin_zone_id
    core_freight_zones ||--o{ analytics_od_route_assignments : destination_zone_id
    meta_dataset_releases ||--o{ analytics_od_route_assignments : network_release_id
    core_zone_connectors ||--o{ analytics_od_route_assignments : origin_connector_id
    core_zone_connectors ||--o{ analytics_od_route_assignments : destination_connector_id
    analytics_od_route_edges {
        bigint assignment_id PK
        integer sequence_no PK
        bigint edge_id FK
    }
    analytics_od_route_assignments ||--o{ analytics_od_route_edges : assignment_id
    core_road_edges ||--o{ analytics_od_route_edges : edge_id
    analytics_hazard_road_impacts {
        bigint hazard_id PK
        bigint edge_id PK
        text impact_version PK
        text method
        double_precision buffer_m
        timestamptz computed_at
    }
    core_hazard_events ||--o{ analytics_hazard_road_impacts : hazard_id
    core_road_edges ||--o{ analytics_hazard_road_impacts : edge_id
```

## Обозначения и ограничения

- meta_ / core_ / analytics_ в именах соответствуют схемам с точкой в БД.
- PK — первичный ключ; FK — внешний ключ; UK — уникальный одиночный ключ.
- || у родителя — ровно одна запись; |o — ноль или одна для nullable FK.
- o{ у ребёнка — от нуля до многих записей.
- NULL допустим у полей с пометкой nullable. У releases provenance зависит от
  режима: synthetic_key обязателен только для synthetic, у external он NULL;
  четыре provenance-поля обязательны для external. Остальные поля обязательны.
- У releases два частичных UNIQUE для external/synthetic; у regions составной ключ.
  Все UNIQUE, составные FK и межтабличные проверки описаны в словаре.
- У od_route_edges PK = (assignment_id, sequence_no); у hazard_road_impacts
  PK = (hazard_id, edge_id, impact_version). Поля PK с FK имеют обе роли,
  даже когда краткая схема показывает только PK.
- Связь flow → assignment определяется O-D и выбранной версией графа/расчёта;
  прямой FK в flow не нужен: один flow может анализироваться на разных графах.

## Просмотр и обновление

На GitHub этот README отображает схему. Для большой схемы используй масштабирование.
При изменении er-v0.mmd обновляй блок Mermaid выше. ER не исполняет SQL.

## Исправления review GOGSIM

Для dataset_releases nullable provenance допустим только в synthetic-режиме;
external по-прежнему требует полный provenance. synthetic_key имеет отдельный
уникальный индекс, поэтому NULL checksum не создаёт дыру в repeatability.
transport_modes входит в стартовый набор из шести таблиц и связан с freight_flows.
