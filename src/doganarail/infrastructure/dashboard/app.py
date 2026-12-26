"""Servizio dashboard: si iscrive al canale Redis su cui il gateway pubblica
i DecisionEvent e inoltra ogni evento ai browser collegati tramite WebSocket.
- EventHub tiene l'elenco dei browser collegati e gli ultimi eventi ricevuti, così chi
  apre la pagina vede subito la storia recente.
- subscribe ascolta Redis in un'attività in background; se Redis non è raggiungibile
  riprova ogni 2 secondi, senza fermare il servizio.
- Ogni messaggio inviato al browser indica se l'evento è "history" (già avvenuto) o
  "live" (appena arrivato): solo per questi ultimi la pagina misura il ritardo tra la
  decisione e la visualizzazione.
"""

import asyncio
import json
import logging
import os
from collections import deque
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import ValidationError
from redis import asyncio as aioredis

from doganarail import __version__
from doganarail.core.models import DecisionEvent
from doganarail.infrastructure.event_bus import DEFAULT_CHANNEL

STATIC_DIR = Path(__file__).parent / "static"
HISTORY_SIZE = 100
RETRY_SECONDS = 2.0

logger = logging.getLogger(__name__)


class EventHub:
    """Browser collegati e ultimi eventi ricevuti."""

    def __init__(self, history_size: int = HISTORY_SIZE) -> None:
        self._clients: set[WebSocket] = set()
        self._history: deque[dict] = deque(maxlen=history_size)

    @property
    def client_count(self) -> int:
        return len(self._clients)

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        for event in list(self._history):
            await websocket.send_text(json.dumps({"kind": "history", "event": event}))
        self._clients.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self._clients.discard(websocket)

    async def broadcast(self, event: dict) -> None:
        self._history.append(event)
        message = json.dumps({"kind": "live", "event": event})
        for websocket in list(self._clients):
            try:
                await websocket.send_text(message)
            except Exception:
                self.disconnect(websocket)


def parse_event(raw: bytes | str) -> dict | None:
    """Valida il messaggio arrivato da Redis; None se non è un DecisionEvent."""
    try:
        return DecisionEvent.model_validate_json(raw).model_dump(mode="json")
    except ValidationError:
        logger.warning("messaggio ignorato: non è un DecisionEvent valido")
        return None


async def subscribe(redis_url: str, channel: str, hub: EventHub) -> None:
    """Ascolta il canale Redis e inoltra gli eventi; riprova se Redis non risponde."""
    while True:
        client = aioredis.from_url(redis_url)
        pubsub = client.pubsub(ignore_subscribe_messages=True)
        try:
            await pubsub.subscribe(channel)
            logger.info("iscritto al canale %s", channel)
            async for message in pubsub.listen():
                event = parse_event(message["data"])
                if event is not None:
                    await hub.broadcast(event)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.warning("Redis non raggiungibile, nuovo tentativo tra %.0f s", RETRY_SECONDS)
            await asyncio.sleep(RETRY_SECONDS)
        finally:
            with suppress(Exception):
                await pubsub.aclose()
                await client.aclose()


def create_app(redis_url: str | None = None, channel: str = DEFAULT_CHANNEL) -> FastAPI:
    hub = EventHub()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(subscribe(redis_url, channel, hub)) if redis_url else None
        yield
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    app = FastAPI(title="DoganaRail dashboard", version=__version__, lifespan=lifespan)
    app.state.hub = hub

    @app.get("/health")
    async def health() -> dict[str, str | int]:
        return {"status": "ok", "browsers": hub.client_count}

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.websocket("/ws")
    async def events(websocket: WebSocket) -> None:
        await hub.connect(websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            hub.disconnect(websocket)

    return app


logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
app = create_app(os.getenv("REDIS_URL"), os.getenv("EVENTS_CHANNEL", DEFAULT_CHANNEL))
