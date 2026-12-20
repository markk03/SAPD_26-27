"""RedisEventBus: pubblica gli eventi su Redis, da cui li riceve la dashboard.
È l'Adapter tra l'interfaccia EventBus del core e la libreria Redis, che accetta
solo testo: per questo l'evento viene trasformato in JSON prima di pubblicarlo.
"""

from redis import Redis

from doganarail.core.event_bus import EventBus
from doganarail.core.models import DecisionEvent

DEFAULT_CHANNEL = "doganarail.events"


class RedisEventBus(EventBus):
    def __init__(self, redis: Redis, channel: str = DEFAULT_CHANNEL) -> None:
        self._redis = redis
        self._channel = channel

    def publish(self, event: DecisionEvent) -> None:
        self._redis.publish(self._channel, self._serialize(event))

    def _serialize(self, event: DecisionEvent) -> str:
        """Trasforma l'evento in JSON: è il formato che riceve la dashboard."""
        return event.model_dump_json()
