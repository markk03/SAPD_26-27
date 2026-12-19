"""Decoratori dei detector: aggiungono a qualunque Detector il controllo del tempo e la gestione degli errori,
senza modificare i detector, che restano dedicati al solo rilevamento.
Il TimeoutDecorator trasforma un'analisi troppo lenta in un errore;
l'ErrorHandlingDecorator intercetta qualunque errore, compreso quello del timeout,
e lo converte in verdetto tramite la FailurePolicy."""

from abc import ABC
from concurrent.futures import ThreadPoolExecutor

from doganarail.core.detector import Detector
from doganarail.core.failure import FailurePolicy
from doganarail.core.models import RequestContext, Verdict


class DetectorDecorator(Detector, ABC):
    """Implementa Detector e delega all'oggetto wrapped."""

    def __init__(self, wrapped: Detector) -> None:
        if type(self) is DetectorDecorator:
            raise TypeError("DetectorDecorator è astratta: usare una sua sottoclasse")
        self._wrapped = wrapped

    def analyze(self, text: str, context: RequestContext) -> Verdict:
        return self._wrapped.analyze(text, context)


class TimeoutDecorator(DetectorDecorator):
    """Interrompe l'attesa oltre il tempo limite e la trasforma in un errore (TimeoutError)."""

    def __init__(
        self,
        wrapped: Detector,
        timeout_ms: int,
        executor: ThreadPoolExecutor | None = None,
    ) -> None:
        super().__init__(wrapped)
        if timeout_ms <= 0:
            raise ValueError("timeout_ms deve essere maggiore di zero")
        self._timeout_ms = timeout_ms
        self._executor = executor or ThreadPoolExecutor(
            max_workers=4, thread_name_prefix="detector"
        )

    def analyze(self, text: str, context: RequestContext) -> Verdict:
        return self._run_with_timeout(text, context)

    def _run_with_timeout(self, text: str, context: RequestContext) -> Verdict:
        future = self._executor.submit(self._wrapped.analyze, text, context)
        return future.result(timeout=self._timeout_ms / 1000)


class ErrorHandlingDecorator(DetectorDecorator):
    """Intercetta qualunque errore e lo converte in verdetto tramite la FailurePolicy."""

    def __init__(self, wrapped: Detector, policy: FailurePolicy) -> None:
        super().__init__(wrapped)
        self._policy = policy

    def setPolicy(self, policy: FailurePolicy) -> None:
        self._policy = policy

    def analyze(self, text: str, context: RequestContext) -> Verdict:
        try:
            return self._wrapped.analyze(text, context)
        except Exception as error:
            return self._handle_error(error)

    def _handle_error(self, error: Exception) -> Verdict:
        return self._policy.onFailure(error)
