"""Interfaccia Detector: la strategia comune a tutti i controlli.
Ogni detector riceve il testo da controllare e il contesto della richiesta e restituisce
un Verdict. Il PipelineOrchestrator, i decoratori e il DetectorRegistry conoscono solo
questa interfaccia, mai le classi concrete: per aggiungere un detector basta una nuova
sottoclasse. """

from abc import ABC, abstractmethod

from doganarail.core.models import RequestContext, Verdict


class Detector(ABC):

    @abstractmethod
    def analyze(self, text: str, context: RequestContext) -> Verdict:
        """Controlla il testo e restituisce il verdetto."""
