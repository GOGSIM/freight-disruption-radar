"""Immutable, graph-versioned local scenario records."""

from alembic import op

revision = "202611090001"
down_revision = "202610230001"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE analytics.scenarios (
            id uuid PRIMARY KEY,
            name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 80),
            data_pack text NOT NULL CHECK (data_pack ~ '[^[:space:]]'),
            graph_version text NOT NULL CHECK (graph_version ~ '[^[:space:]]'),
            network_release_id bigint NOT NULL,
            published boolean NOT NULL DEFAULT false,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE analytics.scenario_edge_overrides (
            scenario_id uuid NOT NULL REFERENCES analytics.scenarios(id) ON DELETE RESTRICT,
            edge_id bigint NOT NULL,
            blocked boolean NOT NULL DEFAULT false,
            risk_override double precision,
            PRIMARY KEY (scenario_id, edge_id),
            CHECK ((blocked AND risk_override IS NULL) OR
                   (NOT blocked AND risk_override IS NOT NULL AND
                    risk_override BETWEEN 0 AND 1 AND
                    risk_override < 'Infinity'::double precision))
        );
        CREATE TABLE analytics.scenario_results (
            id uuid PRIMARY KEY,
            scenario_id uuid NOT NULL REFERENCES analytics.scenarios(id) ON DELETE RESTRICT,
            status text NOT NULL CHECK (status IN ('ok', 'unreachable')),
            graph_version text NOT NULL,
            risk_version text NOT NULL,
            request jsonb NOT NULL,
            response jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX ix_scenario_results_scenario
            ON analytics.scenario_results(scenario_id, created_at DESC);
        CREATE FUNCTION analytics.reject_scenario_mutation() RETURNS trigger
        LANGUAGE plpgsql AS $$ BEGIN
            IF TG_TABLE_NAME = 'scenarios' AND TG_OP = 'UPDATE'
               AND NOT OLD.published AND NEW.published
               AND (NEW.id,NEW.name,NEW.data_pack,NEW.graph_version,NEW.network_release_id,
                    NEW.created_at) IS NOT DISTINCT FROM
                   (OLD.id,OLD.name,OLD.data_pack,OLD.graph_version,OLD.network_release_id,
                    OLD.created_at) THEN
                IF NOT EXISTS (
                    SELECT 1 FROM analytics.scenario_edge_overrides
                    WHERE scenario_id=NEW.id
                ) THEN RAISE EXCEPTION 'Published scenario needs an override'; END IF;
                RETURN NEW;
            END IF;
            RAISE EXCEPTION 'Published scenarios and results are immutable';
        END $$;
        CREATE FUNCTION analytics.reject_late_scenario_override() RETURNS trigger
        LANGUAGE plpgsql AS $$ BEGIN
            IF (SELECT published FROM analytics.scenarios WHERE id=NEW.scenario_id FOR UPDATE)
            THEN RAISE EXCEPTION 'Published scenario overrides are immutable'; END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER scenarios_immutable BEFORE UPDATE OR DELETE ON analytics.scenarios
            FOR EACH ROW EXECUTE FUNCTION analytics.reject_scenario_mutation();
        CREATE TRIGGER scenario_overrides_immutable
            BEFORE UPDATE OR DELETE ON analytics.scenario_edge_overrides
            FOR EACH ROW EXECUTE FUNCTION analytics.reject_scenario_mutation();
        CREATE TRIGGER scenario_overrides_no_late_insert
            BEFORE INSERT ON analytics.scenario_edge_overrides
            FOR EACH ROW EXECUTE FUNCTION analytics.reject_late_scenario_override();
        CREATE TRIGGER scenario_results_immutable
            BEFORE UPDATE OR DELETE ON analytics.scenario_results
            FOR EACH ROW EXECUTE FUNCTION analytics.reject_scenario_mutation();
    """)


def downgrade():
    op.execute("""
        DROP TABLE analytics.scenario_results;
        DROP TABLE analytics.scenario_edge_overrides;
        DROP TABLE analytics.scenarios;
        DROP FUNCTION analytics.reject_scenario_mutation();
        DROP FUNCTION analytics.reject_late_scenario_override();
    """)
