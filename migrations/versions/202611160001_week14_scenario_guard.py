from alembic import op

revision = '202611160001'
down_revision = '202611100001'
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
CREATE OR REPLACE FUNCTION analytics.reject_scenario_mutation()
RETURNS trigger
        LANGUAGE plpgsql AS $$ BEGIN
            IF TG_TABLE_NAME <> 'scenarios' OR TG_OP <> 'UPDATE' THEN
                RAISE EXCEPTION 'Published scenarios and results are immutable';
            END IF;
            IF NOT OLD.published AND NEW.published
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
    """)


def downgrade():
    op.execute("""
CREATE OR REPLACE FUNCTION analytics.reject_scenario_mutation()
RETURNS trigger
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
    """)
