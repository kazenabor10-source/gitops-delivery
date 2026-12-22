from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from quotes_api import pricing
from quotes_api.app import create_app

PARCEL = {"weight_kg": "2", "length_cm": 20, "width_cm": 20, "height_cm": 10}


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    return TestClient(app, raise_server_exceptions=False)


def test_heavy_parcel_is_charged_by_weight(client):
    response = client.post("/v1/quotes", json=PARCEL)
    assert response.status_code == 200
    assert response.json() == {"price": "8.90", "currency": "CAD", "billable_weight_kg": "2"}


def test_large_light_parcel_is_charged_by_size():
    assert pricing.billable_weight(Decimal(1), 50, 50, 40) == 20


def test_half_cents_round_up():
    # 14.00 + 2.75 * 0.1 = 14.275
    assert pricing.quote(Decimal("0.1"), 1, 1, 1, pricing.Speed.EXPRESS) == Decimal("14.28")


@pytest.mark.parametrize("bad", [{"weight_kg": "0"}, {"length_cm": -1}, {"speed": "warp"}])
def test_invalid_parcels_are_rejected(client, bad):
    assert client.post("/v1/quotes", json=PARCEL | bad).status_code == 422


def test_metrics_use_route_templates_and_ignore_probes(client):
    client.get("/healthz")
    client.get("/no/such/path/123")
    client.post("/v1/quotes", json=PARCEL)
    text = client.get("/metrics").text
    assert 'http_requests_total{method="POST",route="/v1/quotes",status="200"} 1.0' in text
    assert "healthz" not in text
    assert "123" not in text


def test_unhandled_errors_are_counted_as_500(app, client):
    @app.get("/boom")
    def boom():
        raise RuntimeError("boom")

    assert client.get("/boom").status_code == 500
    assert 'route="/boom",status="500"} 1.0' in client.get("/metrics").text
