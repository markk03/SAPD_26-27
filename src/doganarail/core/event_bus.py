"""Interfaccia del bus degli eventi. Il core la usa senza sapere che il bus è Redis:
   l'implementazione concreta, RedisEventBus, sta nel livello infrastructure.
"""
from abc import ABC, abstractmethod

from doganarail.core.models import DecisionEvent


class EventBus(ABC):

    @abstractmethod
    def publish(self, event: DecisionEvent) -> None:
        """Pubblica l'evento sul bus, da cui la dashboard lo riceve."""
