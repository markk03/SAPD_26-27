from fastapi.testclient import TestClient

from doganarail.infrastructure.dashboard.app import app as dashboard_app
from doganarail.main import app as gateway_app


def test_gateway_health():
    assert TestClient(gateway_app).get("/health").json() == {"status": "ok"}


def test_dashboard_serves_page_and_health():
    client = TestClient(dashboard_app)
    assert client.get("/health").json() == {"status": "ok"}
    page = client.get("/")
    assert page.status_code == 200
    assert "DoganaRail" in page.text
