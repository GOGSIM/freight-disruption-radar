-- W11 reference design only; migration mechanics belong to participant #3.
-- Apply after the W4 road schema, to a disposable PostgreSQL/PostGIS DB.
CREATE SCHEMA IF NOT EXISTS analytics;

CREATE TABLE analytics.scenarios (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 80),
    owner_key text NOT NULL CHECK (owner_key ~ '[^[:space:]]'),
    network_release_id bigint NOT NULL REFERENCES meta.dataset_releases(id),
    graph_version text NOT NULL CHECK (graph_version ~ '[^[:space:]]'),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, network_release_id, graph_version)
);
CREATE INDEX ix_scenarios_owner_created ON analytics.scenarios(owner_key, created_at DESC);

CREATE TABLE analytics.scenario_edge_overrides (
    scenario_id bigint NOT NULL,
    network_release_id bigint NOT NULL,
    graph_version text NOT NULL,
    edge_id bigint NOT NULL,
    blocked boolean NOT NULL DEFAULT false,
    risk_override double precision CHECK (risk_override >= 0 AND risk_override <= 1),
    PRIMARY KEY (scenario_id, edge_id),
    FOREIGN KEY (scenario_id, network_release_id, graph_version)
        REFERENCES analytics.scenarios(id, network_release_id, graph_version) ON DELETE CASCADE,
    FOREIGN KEY (edge_id, network_release_id, graph_version)
        REFERENCES core.road_edges(id, network_release_id, graph_version),
    CHECK (blocked OR risk_override IS NOT NULL)
);
CREATE INDEX ix_scenario_overrides_edge ON analytics.scenario_edge_overrides(edge_id);

CREATE TABLE analytics.scenario_results (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    scenario_id bigint NOT NULL,
    network_release_id bigint NOT NULL,
    graph_version text NOT NULL,
    origin_node_id bigint NOT NULL,
    destination_node_id bigint NOT NULL,
    calculation_version text NOT NULL CHECK (calculation_version ~ '[^[:space:]]'),
    risk_version text NOT NULL CHECK (risk_version ~ '[^[:space:]]'),
    risk_lambda double precision NOT NULL CHECK (risk_lambda >= 0 AND risk_lambda < 'Infinity'::double precision),
    request_context jsonb NOT NULL CHECK (jsonb_typeof(request_context) = 'object'),
    result jsonb NOT NULL CHECK (jsonb_typeof(result) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (scenario_id, network_release_id, graph_version)
        REFERENCES analytics.scenarios(id, network_release_id, graph_version) ON DELETE CASCADE,
    FOREIGN KEY (origin_node_id, network_release_id, graph_version)
        REFERENCES core.road_nodes(id, network_release_id, graph_version),
    FOREIGN KEY (destination_node_id, network_release_id, graph_version)
        REFERENCES core.road_nodes(id, network_release_id, graph_version)
);
CREATE INDEX ix_scenario_results_history ON analytics.scenario_results(scenario_id, created_at DESC);
