"""Test della dashboard: pagina, WebSocket, storia recente e validazione degli eventi."""

import asyncio

from fastapi.testclient import TestClient

from doganarail.core.models import DecisionEvent
from doganarail.infrastructure.dashboard.app import EventHub, create_app, parse_event


def make_event(**overrides) -> dict:
    fields = {
        "request_id": "req-1",
        "rule": "IO-001",
        "severity": "high",
        "action": "block",
        "redacted_txt": "<script>alert(1)</script>",
        "phase": "output",
    }
    fields.update(overrides)
    return DecisionEvent(**fields).model_dump(mode="json")


def test_health_reports_connected_browsers():
    with TestClient(create_app()) as client:
        assert client.get("/health").json() == {"status": "ok", "browsers": 0}


def test_page_never_inserts_event_text_as_html():
    page = TestClient(create_app()).get("/").text
    assert "textContent" in page
    assert "innerHTML" not in page
    assert "insertAdjacentHTML" not in page


def test_browser_receives_live_events():
    app = create_app()
    with TestClient(app) as client, client.websocket_connect("/ws") as websocket:
        client.portal.call(app.state.hub.broadcast, make_event())
        message = websocket.receive_json()
    assert message["kind"] == "live"
    assert message["event"]["rule"] == "IO-001"


def test_new_browser_receives_recent_history():
    app = create_app()
    asyncio.run(app.state.hub.broadcast(make_event(request_id="vecchio")))
    with TestClient(app) as client, client.websocket_connect("/ws") as websocket:
        message = websocket.receive_json()
    assert message == {
        "kind": "history",
        "event": make_event(request_id="vecchio") | {"timestamp": message["event"]["timestamp"]},
    }


def test_history_keeps_only_the_latest_events():
    hub = EventHub(history_size=3)
    for i in range(5):
        asyncio.run(hub.broadcast(make_event(request_id=f"r{i}")))
    assert [e["request_id"] for e in hub._history] == ["r2", "r3", "r4"]


def test_valid_redis_message_is_accepted():
    raw = DecisionEvent(**make_event()).model_dump_json()
    assert parse_event(raw)["action"] == "block"


def test_invalid_redis_message_is_ignored():
    assert parse_event(b'{"non": "un evento"}') is None
    assert parse_event(b"testo qualsiasi") is None
