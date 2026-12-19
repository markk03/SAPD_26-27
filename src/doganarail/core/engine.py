"""Il motore di decisione: la funzione decide riceve i verdetti di una fase,
 sceglie l'azione finale, prepara il testo da restituire, crea il DecisionEvent
e avvisa gli osservatori."""

import logging

from doganarail.core.models import Action, Decision, DecisionEvent, RequestContext, Verdict
from doganarail.core.observer import EventObserver, EventPublisher

logger = logging.getLogger(__name__)

REDACTION_PLACEHOLDER = "[OSCURATO]"
EXCERPT_MAX_CHARS = 120


def merge_spans(spans: list[tuple[int, int]], text_length: int) -> list[tuple[int, int]]:
    """Ordina le porzioni, le limita alla lunghezza del testo e unisce quelle sovrapposte."""
    clamped = sorted(
        (max(0, start), min(end, text_length)) for start, end in spans if start < text_length
    )
    merged: list[tuple[int, int]] = []
    for start, end in clamped:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def redact(text: str, spans: list[tuple[int, int]]) -> str:
    """Sostituisce ogni porzione con [OSCURATO]."""
    pieces: list[str] = []
    cursor = 0
    for start, end in merge_spans(spans, len(text)):
        pieces.append(text[cursor:start])
        pieces.append(REDACTION_PLACEHOLDER)
        cursor = end
    pieces.append(text[cursor:])
    return "".join(pieces)


def collect_errors(verdicts: list[Verdict]) -> str | None:
    """Errori di tutti i verdetti, nel formato "detector: errore"; None se nessuno."""
    errors = [f"{v.detector}: {v.error}" for v in verdicts if v.error]
    return "; ".join(errors) or None


def excerpt(text: str, max_chars: int) -> str:
    """Tronca il testo (già oscurato) per l'evento."""
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "…"


class DecisionEngine(EventPublisher):
    def __init__(self, excerpt_max_chars: int = EXCERPT_MAX_CHARS) -> None:
        self._observers: list[EventObserver] = []
        self._excerpt_max_chars = excerpt_max_chars


    def addObserver(self, o: EventObserver) -> None:
        if o not in self._observers:
            self._observers.append(o)

    def removeObserver(self, o: EventObserver) -> None:
        if o in self._observers:
            self._observers.remove(o)

    def _notifyAll(self, event: DecisionEvent) -> None:
        for o in self._observers:
            # Un osservatore guasto non deve bloccare la decisione né gli altri osservatori.
            try:
                o.notify(event)
            except Exception:
                logger.exception("osservatore %s non raggiungibile", type(o).__name__)


    def decide(self, verdicts: list[Verdict], text: str, context: RequestContext) -> Decision:
        """Sceglie l'azione finale tra i verdetti di una fase e avvisa gli osservatori.
            L'azione è la più grave; il testo restituito è vuoto se block,
            oscurato se redact, invariato altrimenti. L'evento contiene solo
            un estratto oscurato e troncato del testo e gli errori di tutti i verdetti.
            """
        deciding = self._deciding_verdict(verdicts)
        action = deciding.action if deciding else Action.ALLOW
        all_spans = [span for verdict in verdicts for span in verdict.spans]

        if action is Action.BLOCK:
            decision_text = ""
        elif action is Action.REDACT:
            decision_text = redact(text, all_spans)
        else:
            decision_text = text

        event = DecisionEvent(
            request_id=context.request_id,
            rule=deciding.rule if deciding else None,
            severity=deciding.severity if deciding else None,
            action=action,
            redacted_txt=excerpt(redact(text, all_spans), self._excerpt_max_chars),
            phase=context.phase,
            error=collect_errors(verdicts),
        )
        self._notifyAll(event)
        return Decision(action=action, text=decision_text, event=event)

    @staticmethod
    def _deciding_verdict(verdicts: list[Verdict]) -> Verdict | None:
        """Verdetto che determina l'azione finale; None se non ci sono verdetti."""
        if not verdicts:
            return None
        return max(
            verdicts,
            key=lambda v: (
                v.action.rank,
                v.severity.rank if v.severity else -1,
                v.error is not None,
            ),
        )
