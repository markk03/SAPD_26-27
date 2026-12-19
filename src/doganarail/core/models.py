"""Modelli dei dati del core: verdetto, decisione, evento e contesto della richiesta.
   Vengono utilizzati dai detector, orchestratore, motore di decisione, adapter e dashboard.
"""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Phase = Literal["input", "output"]


class Action(StrEnum):
    """Azione richiesta da un detector o decisa dal motore."""

    ALLOW = "allow"
    FLAG = "flag"
    REDACT = "redact"
    BLOCK = "block"

    @property
    def rank(self) -> int:
        """Gravità dell'azione: block > redact > flag > allow."""
        return _ACTION_RANK[self]


class Severity(StrEnum):
    """Gravità della regola scattata."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

    @property
    def rank(self) -> int:
        """Gravità della severità: high > medium > low."""
        return _SEVERITY_RANK[self]


_ACTION_RANK = {Action.ALLOW: 0, Action.FLAG: 1, Action.REDACT: 2, Action.BLOCK: 3}
_SEVERITY_RANK = {Severity.LOW: 0, Severity.MEDIUM: 1, Severity.HIGH: 2}


class RequestContext(BaseModel):
    """Dati della richiesta passati a ogni detector insieme al testo.
    Lo crea l'interfaccia d'ingresso (livello API), una volta per fase: la stessa
    richiesta ha due contesti con lo stesso request_id, uno di input e uno di output.
    """

    model_config = ConfigDict(frozen=True)

    request_id: str = Field(min_length=1)
    client_id: str = Field(min_length=1)
    phase: Phase


class Verdict(BaseModel):
    """Risultato di un singolo detector su un testo."""

    model_config = ConfigDict(frozen=True)

    detector: str = Field(min_length=1)
    action: Action
    rule: str | None = None
    severity: Severity | None = None
    # Porzioni da oscurare come posizioni nel testo analizzato
    spans: list[tuple[int, int]] = Field(default_factory=list)
    error: str | None = None

    @model_validator(mode="after")
    def _check_consistency(self) -> "Verdict":
        if self.action is Action.ALLOW and (self.rule is not None or self.severity is not None):
            raise ValueError("un verdetto 'allow' non ha regola né severità")
        for start, end in self.spans:
            if start < 0 or end <= start:
                raise ValueError(f"porzione non valida: ({start}, {end})")
        return self


class DecisionEvent(BaseModel):
    """Evento pubblicato a ogni decisione e mostrato in dashboard."""

    model_config = ConfigDict(frozen=True)


    request_id: str
    rule: str | None = None
    severity: Severity | None = None
    action: Action
    redacted_txt: str
    phase: Phase
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    error: str | None = None


class Decision(BaseModel):
    """Esito del motore di decisione su una fase della richiesta."""

    model_config = ConfigDict(frozen=True)

    action: Action
    text: str
    event: DecisionEvent
