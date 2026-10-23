from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.app.main import create_app
from backend.app.schemas import ExposureCommodity

URL = '/api/v1/exposure?run_id=1&freight_release_id=2&assignment_version=v1&period_start=2026-01-01&period_end=2027-01-01'


def test_exposure_no_synthetic_fallback_and_private_errors():
    with TestClient(create_app()) as client:
        with patch('backend.app.db.is_configured', return_value=False):
            assert client.get(URL).status_code == 503
            assert client.get('/api/v1/exposure/options').status_code == 503
        with patch('backend.app.db.is_configured', return_value=True), patch(
            'backend.app.db.route_freight_exposure', side_effect=RuntimeError('secret')):
            response=client.get(URL)
            assert response.status_code == 503
            assert 'secret' not in response.text
        with patch('backend.app.db.is_configured', return_value=True), patch(
            'backend.app.db.route_freight_exposure', side_effect=LookupError('Unknown context')):
            assert client.get(URL).status_code == 404


def test_exposure_validation_and_response():
    with TestClient(create_app()) as client, patch('backend.app.db.is_configured', return_value=True):
        assert client.get(URL.replace('run_id=1','run_id=9223372036854775808')).status_code == 422
        assert client.get(URL.replace('2027-01-01','2025-01-01')).status_code == 422
        assert client.get(URL.replace('assignment_version=v1','assignment_version=%20')).status_code == 422
        response=dict(run_id='1',freight_release_id='2',assignment_version='v1',period_start='2026-01-01',
                      period_end='2027-01-01',temporal_overlap=True,commodities=[])
        with patch('backend.app.db.route_freight_exposure', return_value=response):
            assert client.get(URL).json() == response


def test_exposure_rejects_invalid_aggregates():
    valid=dict(commodity_id='1',commodity='Food',total_flows=3,assigned_flows=2,exposed_flows=1,
               total_tonnage=100,exposed_tonnage=10)
    for override in ({'exposed_flows':3}, {'assigned_flows':4}, {'exposed_tonnage':101},
                     {'total_tonnage':float('nan')}, {'exposed_tonnage':float('inf')}):
        with pytest.raises(ValidationError):
            ExposureCommodity.model_validate({**valid, **override})
