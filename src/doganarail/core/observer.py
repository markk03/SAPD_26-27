"""Observer: EventPublisher, EventObserver ed EventForwarder.
È la realizzazione a livello di classi del publish-subscribe architetturale:
il DecisionEngine (EventPublisher) avvisa gli osservatori registrati a ogni decisione,
senza sapere chi sono né come mostrano l'evento.
"""

import logging
from abc import ABC, abstractmethod

from doganarail.core.event_bus import EventBus
from doganarail.core.models import DecisionEvent

logger = logging.getLogger(__name__)


class EventObserver(ABC):

    @abstractmethod
    def notify(self, event: DecisionEvent) -> None:
        """Riceve un evento di decisione."""


class EventPublisher(ABC):

    @abstractmethod
    def addObserver(self, o: EventObserver) -> None:
        """Registra un osservatore."""

    @abstractmethod
    def removeObserver(self, o: EventObserver) -> None:
        """Rimuove un osservatore registrato."""

    @abstractmethod
    def _notifyAll(self, event: DecisionEvent) -> None:
        """Avvisa tutti gli osservatori registrati."""


class EventForwarder(EventObserver):
    """Osservatore concreto: inoltra ogni evento sul bus, da cui la dashboard lo riceve."""

    def __init__(self, bus: EventBus) -> None:
        self._bus = bus  

    def notify(self, event: DecisionEvent) -> None:
        self._bus.publish(event)
