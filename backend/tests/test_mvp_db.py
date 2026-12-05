from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest

from backend.app import db
from backend.app.mvp import MvpResponse, snapshot, routing_pack
from backend.app.routing import build_router_registry
from backend.tests.test_route_immutability_db import insert_assignment

pytestmark=pytest.mark.skipif(not db.is_configured(),reason='Requires migrated disposable DATABASE_URL')


@pytest.fixture(scope='module')
def context():
    label='w8-'+uuid4().hex[:12]
    fixture=(Path(__file__).parents[2]/'database/tests/od_routes_fixture.sql').read_text().replace('w7-native',label).replace('w7_native',label.replace('-','_'))
    with db.connect() as conn:
        conn.execute(fixture)
        release=conn.execute('SELECT id FROM meta.dataset_releases WHERE synthetic_key=%s',(label+'-test',)).fetchone()['id']
        connectors=conn.execute('SELECT id,zone_id FROM core.zone_connectors WHERE network_release_id=%s ORDER BY road_node_id',(release,)).fetchall()
        graph=dict(release=release,version=label,origin=connectors[0],destination=connectors[1])
        insert_assignment(conn,graph)
        conn.execute('''INSERT INTO core.freight_flows(source_release_id,source_record_id,origin_zone_id,destination_zone_id,commodity_id,transport_mode_id,period_start,period_end,tonnage)
            SELECT source_release_id,'missing-route',destination_zone_id,origin_zone_id,commodity_id,transport_mode_id,period_start,period_end,25
            FROM core.freight_flows WHERE source_release_id=%s LIMIT 1''',(release,))
        run=conn.execute('SELECT id FROM analytics.impact_runs WHERE network_release_id=%s',(release,)).fetchone()['id']
    return run,release,'baseline',date(2026,1,1),date(2027,1,1)


def test_mvp_preserves_period_versions_and_deduplicates_flows(context):
    result=MvpResponse.model_validate(snapshot(*context))
    row=result.exposure.commodities[0]
    assert (row.total_tonnage,row.exposed_tonnage)==(175,150)
    assert (row.total_flows,row.assigned_flows,row.exposed_flows)==(3,2,2)
    assert result.layers['affected'].total==2
    assert result.layers['freight'].total==2
    assert sorted(f['properties']['outbound_tonnage'] for f in result.layers['freight'].features)==[25,150]
    assert [f['properties']['tonnage'] for f in result.layers['load'].features]==[150,150]
    assert len(result.routes)==1
    assert result.context.freight_provenance=='synthetic'
    assert result.context.network_release_id==str(context[1])
    assert routing_pack(build_router_registry(),snapshot(*context)) is None


def test_mvp_missing_context_and_non_overlapping_period(context):
    run,release,version,start,end=context
    with pytest.raises(LookupError):
        snapshot(run,release,'unknown-version',start,end)
    result=snapshot(run,release,version,date(2028,1,1),date(2029,1,1))
    assert result['exposure']['temporal_overlap'] is False
    assert result['exposure']['commodities']==[]
    assert result['layers']['freight']['total']==0
    assert result['layers']['load']['total']==0
    assert result['routes']==[]


def test_hazard_popup_metadata_matches_the_selected_database_event(context):
    from fastapi.testclient import TestClient
    from backend.app.main import create_app
    from backend.app.routing import RouterRegistry

    result = snapshot(*context)
    with db.connect() as conn:
        expected = conn.execute('''
            SELECT t.name, s.code AS source_code, h.source_record_id,
                   h.start_at::text, h.end_at::text
            FROM core.hazard_events h
            JOIN core.hazard_types t ON t.id=h.hazard_type_id
            JOIN meta.dataset_releases r ON r.id=h.source_release_id
            JOIN meta.data_sources s ON s.id=r.source_id WHERE h.id=%s
        ''', (result['context']['hazard_id'],)).fetchone()
    app = create_app(router_registry=RouterRegistry.from_data_packs({}))
    response = TestClient(app).get('/api/v1/mvp', params=dict(
        run_id=context[0], freight_release_id=context[1], assignment_version=context[2],
        period_start=context[3].isoformat(), period_end=context[4].isoformat(),
    ))
    assert response.status_code == 200, response.text
    features = response.json()['layers']['hazards']['features']
    assert features
    for feature in features:
        assert {key: feature['properties'][key] for key in expected} == expected


def test_map_truncation_never_changes_analytics(context,monkeypatch):
    monkeypatch.setattr('backend.app.mvp.LIMIT',1)
    result=snapshot(*context)
    assert result['layers']['roads']['truncated'] is True
    assert result['layers']['roads']['total']==2
    assert len(result['layers']['roads']['features'])==1
    assert result['exposure']['commodities'][0]['exposed_tonnage']==150
    assert routing_pack(build_router_registry(),result) is None


def test_destination_only_zone_is_kept_with_zero_outbound():
    selected = context.__wrapped__()
    with db.connect() as conn:
        conn.execute("DELETE FROM core.freight_flows WHERE source_release_id=%s AND source_record_id='missing-route'", (selected[1],))
    result = snapshot(*selected)
    assert result['layers']['freight']['total'] == 2
    assert sorted(f['properties']['outbound_tonnage'] for f in result['layers']['freight']['features']) == [0, 150]
