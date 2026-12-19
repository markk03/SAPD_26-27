"""FailurePolicy riguarda la strategia da applicare quando un detector si guasta.
Quando un detector solleva un errore o supera il tempo limite, l'ErrorHandlingDecorator
chiama onFailure sulla politica impostata, che restituisce il verdetto da usare al posto
di quello che il detector non è riuscito a produrre.
- BlockPolicy rifiuta il messaggio: verdetto block. In input si usa sempre questa.
- AllowPolicy lascia proseguire il messaggio ma lo segnala come non controllato:
  verdetto flag. Si può scegliere solo per l'output, dal file di configurazione.
"""

from abc import ABC, abstractmethod

from doganarail.core.models import Action, Verdict


def describe_error(error: Exception) -> str:
    """Descrizione del guasto da mettere nel verdetto."""
    if isinstance(error, TimeoutError):
        return "timeout"
    return type(error).__name__


class FailurePolicy(ABC):

    def __init__(self, detector: str) -> None:
        self.detector = detector  # nome del detector a cui la politica è associata

    @abstractmethod
    def onFailure(self, error: Exception) -> Verdict:
        """Restituisce il verdetto da usare al posto di quello del detector guasto."""


class BlockPolicy(FailurePolicy):
    """Rifiuta il messaggio."""

    def onFailure(self, error: Exception) -> Verdict:
        return Verdict(detector=self.detector, action=Action.BLOCK, error=describe_error(error))


class AllowPolicy(FailurePolicy):
    """Lascia proseguire il messaggio, segnalandolo come non controllato."""

    def onFailure(self, error: Exception) -> Verdict:
        return Verdict(detector=self.detector, action=Action.FLAG, error=describe_error(error))
