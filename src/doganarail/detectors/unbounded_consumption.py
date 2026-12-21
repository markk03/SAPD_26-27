"""UnboundedConsumptionDetector: LLM06, fase di input.
Effettua due controlli:
- UC-001 (medium): messaggio più lungo di max_chars;
- UC-002 (high): più di max_requests_per_minute richieste dello stesso client in una
  finestra di 60 secondi.
Ogni richiesta che arriva al detector viene contata, anche se poi viene respinta perché
troppo lunga: anche un tentativo respinto è una richiesta, e un client che manda di
continuo messaggi enormi sta abusando del servizio. Se scattano entrambi i controlli,
nel verdetto compare il più grave (UC-002).
"""

import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable

from doganarail.core.detector import Detector
from doganarail.core.models import Action, RequestContext, Severity, Verdict

DETECTOR_NAME = "unbounded_consumption"
WINDOW_SECONDS = 60.0


class UnboundedConsumptionDetector(Detector):
    def __init__(
        self,
        max_chars: int,
        max_requests_per_minute: int,
        action: Action | str = Action.BLOCK,
        length_rule: tuple[str, Severity | str] = ("UC-001", Severity.MEDIUM),
        rate_rule: tuple[str, Severity | str] = ("UC-002", Severity.HIGH),
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_chars <= 0 or max_requests_per_minute <= 0:
            raise ValueError("max_chars e max_requests_per_minute devono essere positivi")
        self._max_chars = max_chars
        self._max_requests = max_requests_per_minute
        self._action = Action(action)
        self._length_rule = (length_rule[0], Severity(length_rule[1]))
        self._rate_rule = (rate_rule[0], Severity(rate_rule[1]))
        self._clock = clock
        self._requests: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def analyze(self, text: str, context: RequestContext) -> Verdict:
        count = self._count_request(context.client_id)

        violated: list[tuple[str, Severity]] = []
        if count > self._max_requests:
            violated.append(self._rate_rule)
        if len(text) > self._max_chars:
            violated.append(self._length_rule)

        if not violated:
            return Verdict(detector=DETECTOR_NAME, action=Action.ALLOW)
        rule_id, severity = max(violated, key=lambda rule: rule[1].rank)
        return Verdict(detector=DETECTOR_NAME, action=self._action, rule=rule_id, severity=severity)

    def _count_request(self, client_id: str) -> int:
        """Registra la richiesta e restituisce quante ne ha fatte il client negli ultimi
        60 secondi."""
        now = self._clock()
        with self._lock:
            timestamps = self._requests[client_id]
            while timestamps and timestamps[0] <= now - WINDOW_SECONDS:
                timestamps.popleft()
            timestamps.append(now)
            return len(timestamps)
