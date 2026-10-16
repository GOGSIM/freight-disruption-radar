from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_impacts_requires_database_and_never_returns_fixtures():
    with TestClient(create_app()) as client:
        with patch('backend.app.db.is_configured', return_value=False):
            assert client.get('/api/v1/impacts').status_code == 503
        with patch('backend.app.db.is_configured', return_value=True), patch(
            'backend.app.db.list_impacts', side_effect=RuntimeError('secret connection')):
            response = client.get('/api/v1/impacts')
            assert response.status_code == 503
            assert 'secret' not in response.text


def test_impacts_empty_and_completed_zero_run():
    with TestClient(create_app()) as client, patch('backend.app.db.is_configured', return_value=True):
        with patch('backend.app.db.list_impacts', return_value=[]) as query:
            assert client.get('/api/v1/impacts?limit=5').json() == []
            query.assert_called_once_with(5)
            assert client.get('/api/v1/impacts?limit=201').status_code == 422
        record = dict(run_id='9007199254740993', event='flood', hazard_id='1',
                      network_release_id='2', graph_version='v1', impact_version='v1',
                      method='intersects', buffer_m=0, computed_at='2026-10-15T00:00:00Z',
                      provenance_kind='synthetic', affected_edges=0, length_m=0)
        with patch('backend.app.db.list_impacts', return_value=[record]):
            response = client.get('/api/v1/impacts')
            assert response.status_code == 200
            assert response.json() == [record]


def test_impact_metrics_reject_nonfinite_and_negative_values():
    import pytest
    from pydantic import ValidationError
    from backend.app.schemas import ImpactSummary
    record = dict(run_id='1', event='flood', hazard_id='1', network_release_id='2',
                  graph_version='v1', impact_version='v1', method='intersects', buffer_m=0,
                  computed_at='2026-10-15T00:00:00Z', provenance_kind='synthetic',
                  affected_edges=0, length_m=0)
    for field in ('buffer_m', 'length_m'):
        for value in (float('nan'), float('inf'), float('-inf'), -1):
            with pytest.raises(ValidationError):
                ImpactSummary.model_validate({**record, field: value})
        for value in (0, 1.25):
            assert getattr(ImpactSummary.model_validate({**record, field: value}), field) == value
