CREATE SCHEMA IF NOT EXISTS ml;

CREATE TABLE ml.models (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL CHECK (length(btrim(name)) > 0),
    version text NOT NULL CHECK (length(btrim(version)) > 0),
    artifact_uri text NOT NULL CHECK (length(btrim(artifact_uri)) > 0),
    artifact_sha256 text NOT NULL CHECK (artifact_sha256 ~ '^[a-f0-9]{64}$'),
    metadata jsonb NOT NULL CHECK (jsonb_typeof(metadata) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (name, version)
);

CREATE TABLE ml.model_runs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    model_id bigint NOT NULL REFERENCES ml.models(id),
    network_release_id bigint NOT NULL REFERENCES meta.dataset_releases(id),
    graph_version text NOT NULL CHECK (length(btrim(graph_version)) > 0),
    risk_version text NOT NULL CHECK (length(btrim(risk_version)) > 0),
    context jsonb NOT NULL CHECK (jsonb_typeof(context) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, network_release_id, graph_version),
    UNIQUE (network_release_id, graph_version, risk_version)
);

CREATE TABLE ml.risk_predictions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id bigint NOT NULL,
    network_release_id bigint NOT NULL,
    graph_version text NOT NULL,
    edge_id bigint NOT NULL,
    probability double precision NOT NULL CHECK (probability >= 0 AND probability <= 1),
    predicted_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (run_id, edge_id),
    FOREIGN KEY (run_id, network_release_id, graph_version)
        REFERENCES ml.model_runs(id, network_release_id, graph_version),
    FOREIGN KEY (edge_id, network_release_id, graph_version)
        REFERENCES core.road_edges(id, network_release_id, graph_version)
);
CREATE INDEX ix_risk_predictions_edge ON ml.risk_predictions(edge_id);

CREATE TABLE ml.prediction_explanations (
    prediction_id bigint PRIMARY KEY REFERENCES ml.risk_predictions(id),
    method text NOT NULL CHECK (method = 'shap'),
    output_space text NOT NULL CHECK (output_space IN ('raw', 'probability')),
    base_value double precision NOT NULL CHECK (abs(base_value) < 'Infinity'::double precision),
    features jsonb NOT NULL CHECK (jsonb_typeof(features) = 'array'),
    created_at timestamptz NOT NULL DEFAULT now()
);
