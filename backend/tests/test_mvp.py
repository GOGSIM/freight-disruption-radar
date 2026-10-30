from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import create_app

URL='/api/v1/mvp?run_id=1&freight_release_id=2&assignment_version=v1&period_start=2026-01-01&period_end=2027-01-01'


def test_mvp_validates_context_and_never_falls_back():
    with TestClient(create_app()) as client:
        with patch('backend.app.db.is_configured', return_value=False):
            assert client.get(URL).status_code==503
        assert client.get(URL.replace('run_id=1','run_id=9223372036854775808')).status_code==422
        assert client.get(URL.replace('2027-01-01','2025-01-01')).status_code==422
        assert client.get(URL.replace('assignment_version=v1','assignment_version=%20')).status_code==422
        with patch('backend.app.db.is_configured',return_value=True):
            with patch('backend.app.mvp.snapshot',side_effect=RuntimeError('private database detail')):
                response=client.get(URL)
                assert response.status_code==503
                assert 'private database detail' not in response.text
            with patch('backend.app.mvp.snapshot',side_effect=LookupError('missing')):
                assert client.get(URL).status_code==404


def test_routing_requires_matching_snapshot_not_only_matching_version():
    from backend.app.mvp import routing_pack
    from backend.app.routing import build_router_registry
    registry=build_router_registry()
    graph=registry.entry_for('dev-mini').snapshot
    features=[{'properties':dict(edge_id=str(e.edge_id),from_node_id=str(e.from_node),to_node_id=str(e.to_node),length_m=e.distance_m),
               'geometry':{'type':'LineString','coordinates':e.geometry}} for e in graph.edges]
    result={'context':dict(network_release_id=str(graph.network_release_id),graph_version=graph.graph_version),
            'layers':{'roads':dict(truncated=False,features=features)}}
    assert routing_pack(registry,result)=='dev-mini'
    features[0]['properties']['length_m']+=1
    assert routing_pack(registry,result) is None


def test_mvp_response_contract_is_frozen():
    import json
    from pathlib import Path
    from backend.app.mvp import MvpResponse
    expected=json.loads((Path(__file__).parents[2]/'contracts/mvp-response-v1.json').read_text(encoding='utf-8'))
    assert MvpResponse.model_json_schema()==expected


def test_db_mvp_cannot_enable_legacy_ml_even_for_matching_graph():
    import pytest
    from pydantic import ValidationError
    from backend.app.mvp import MvpContext
    values = {name: 'same' for name, field in MvpContext.model_fields.items() if field.is_required()}
    context = MvpContext(**values)
    assert context.routing_data_pack is None
    assert 'выпуск события' in context.routing_unavailable_reason
    with pytest.raises(ValidationError):
        MvpContext(**values, routing_data_pack='dev-mini')
