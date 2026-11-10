"""Immutable W12 model lineage, captured predictions and explanations."""

from alembic import op

revision = "202611100001"
down_revision = "202611090001"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE SCHEMA IF NOT EXISTS ml;
        CREATE TABLE ml.models (
            model_version text PRIMARY KEY,
            model_name text NOT NULL,
            feature_schema_version text NOT NULL,
            artifact_sha256 text NOT NULL CHECK (artifact_sha256 ~ '^[0-9a-f]{64}$'),
            artifact_uri text NOT NULL,
            calibration_version text,
            decision_threshold double precision CHECK
                (decision_threshold >= 0 AND decision_threshold <= 1),
            metadata jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE ml.model_runs (
            model_version text PRIMARY KEY REFERENCES ml.models(model_version) ON DELETE RESTRICT,
            dataset_sha256 text NOT NULL CHECK (dataset_sha256 ~ '^[0-9a-f]{64}$'),
            split_manifest jsonb NOT NULL,
            metrics jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE ml.prediction_batches (
            batch_fingerprint text PRIMARY KEY CHECK (batch_fingerprint ~ '^[0-9a-f]{64}$'),
            model_version text NOT NULL REFERENCES ml.models(model_version) ON DELETE RESTRICT,
            data_pack text NOT NULL,
            graph_version text NOT NULL,
            hazard_id text NOT NULL,
            impact_version text NOT NULL,
            feature_schema_version text NOT NULL,
            predicted_at timestamptz NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE ml.risk_predictions (
            batch_fingerprint text NOT NULL REFERENCES ml.prediction_batches(batch_fingerprint)
                ON DELETE RESTRICT,
            edge_id bigint NOT NULL,
            probability double precision NOT NULL CHECK
                (probability >= 0 AND probability <= 1 AND
                 probability < 'Infinity'::double precision),
            network_release_id bigint NOT NULL,
            source_release_ids bigint[] NOT NULL,
            feature_cutoff_at timestamptz NOT NULL,
            PRIMARY KEY (batch_fingerprint, edge_id)
        );
        CREATE TABLE ml.prediction_explanations (
            batch_fingerprint text NOT NULL,
            edge_id bigint NOT NULL,
            rank integer NOT NULL CHECK (rank >= 0),
            feature text NOT NULL,
            feature_value double precision NOT NULL,
            contribution double precision NOT NULL,
            base_value double precision NOT NULL,
            method text NOT NULL,
            output_scale text NOT NULL,
            PRIMARY KEY (batch_fingerprint, edge_id, rank),
            FOREIGN KEY (batch_fingerprint, edge_id)
                REFERENCES ml.risk_predictions(batch_fingerprint, edge_id) ON DELETE RESTRICT
        );
        CREATE FUNCTION ml.reject_registry_mutation() RETURNS trigger
        LANGUAGE plpgsql AS $$ BEGIN
            RAISE EXCEPTION 'Published ML registry records are immutable';
        END $$;
        CREATE TRIGGER models_immutable BEFORE UPDATE OR DELETE ON ml.models
            FOR EACH ROW EXECUTE FUNCTION ml.reject_registry_mutation();
        CREATE TRIGGER model_runs_immutable BEFORE UPDATE OR DELETE ON ml.model_runs
            FOR EACH ROW EXECUTE FUNCTION ml.reject_registry_mutation();
        CREATE TRIGGER batches_immutable BEFORE UPDATE OR DELETE ON ml.prediction_batches
            FOR EACH ROW EXECUTE FUNCTION ml.reject_registry_mutation();
        CREATE TRIGGER predictions_immutable BEFORE UPDATE OR DELETE ON ml.risk_predictions
            FOR EACH ROW EXECUTE FUNCTION ml.reject_registry_mutation();
        CREATE TRIGGER explanations_immutable BEFORE UPDATE OR DELETE ON ml.prediction_explanations
            FOR EACH ROW EXECUTE FUNCTION ml.reject_registry_mutation();
    """)


def downgrade():
    op.execute("""
        DROP TABLE ml.prediction_explanations;
        DROP TABLE ml.risk_predictions;
        DROP TABLE ml.prediction_batches;
        DROP TABLE ml.model_runs;
        DROP TABLE ml.models;
        DROP FUNCTION ml.reject_registry_mutation();
        DROP SCHEMA ml;
    """)
