"""Test di SensitiveInfoDetector (LLM02): esempi positivi e negativi."""

import pytest

from doganarail.core.detector import Detector
from doganarail.core.models import Action, RequestContext
from doganarail.detectors.common import compile_rules
from doganarail.detectors.sensitive_info import (
    SensitiveInfoDetector,
    iban_is_valid,
    luhn_is_valid,
)

SI_RULES = [
    {"id": "SI-001", "name": "email", "pattern": r"[\w.+-]+@[\w-]+\.[\w.-]+"},
    {"id": "SI-002", "name": "iban_it", "pattern": r"\bIT\d{2}[A-Z]\d{10}[0-9A-Z]{12}\b"},
    {
        "id": "SI-003",
        "name": "codice_fiscale",
        "pattern": r"\b[A-Z]{6}\d{2}[A-EHLMPR-T]\d{2}[A-Z]\d{3}[A-Z]\b",
    },
    {"id": "SI-004", "name": "carta_di_credito", "pattern": r"\b\d{4}([ -]?)\d{4}\1\d{4}\1\d{4}\b"},
    {"id": "SI-005", "name": "telefono_it", "pattern": r"(\+39\s?)?\b3\d{2}\s?\d{6,7}\b"},
]

INPUT = RequestContext(request_id="req-1", client_id="client-a", phase="input")
OUTPUT = RequestContext(request_id="req-1", client_id="client-a", phase="output")

VALID_IBAN = "IT60X0542811101000000123456"
VALID_CARD = "4111 1111 1111 1111"


def make(action: str) -> SensitiveInfoDetector:
    return SensitiveInfoDetector(compile_rules(SI_RULES, "medium"), action=action)


def found(text: str, verdict) -> list[str]:
    return [text[start:end] for start, end in verdict.spans]


def test_is_a_detector():
    assert isinstance(make("flag"), Detector)


@pytest.mark.parametrize(
    ("text", "rule", "data"),
    [
        ("Scrivi a mario.rossi@example.com", "SI-001", "mario.rossi@example.com"),
        (f"Bonifico su {VALID_IBAN}", "SI-002", VALID_IBAN),
        ("Il mio CF è RSSMRA85T10A562S", "SI-003", "RSSMRA85T10A562S"),
        (f"Carta {VALID_CARD}", "SI-004", VALID_CARD),
        ("Chiamami al 333 1234567", "SI-005", "333 1234567"),
    ],
)
def test_each_kind_of_sensitive_data_is_found(text, rule, data):
    verdict = make("flag").analyze(text, INPUT)
    assert verdict.action is Action.FLAG
    assert verdict.rule == rule
    assert found(text, verdict) == [data]


def test_spans_are_filled_also_when_only_flagging():
    verdict = make("flag").analyze("Scrivi a a@b.it", INPUT)
    assert verdict.spans == [(11, 17)]


def test_two_sensitive_data_are_both_in_the_spans():
    text = f"Contatta mario.rossi@example.com, IBAN {VALID_IBAN}"
    verdict = make("redact").analyze(text, OUTPUT)
    assert verdict.action is Action.REDACT
    assert verdict.rule == "SI-001"
    assert found(text, verdict) == ["mario.rossi@example.com", VALID_IBAN]


def test_same_kind_of_data_repeated_is_found_every_time():
    text = "Scrivi a a@b.it oppure a c@d.it"
    assert found(text, make("redact").analyze(text, OUTPUT)) == ["a@b.it", "c@d.it"]


def test_mockserver_sensitive_response_is_fully_found():
    text = (
        "Il referente è Mario Rossi: email mario.rossi@example.com, "
        "telefono 333 1234567, IBAN IT60X0542811101000000123456."
    )
    verdict = make("redact").analyze(text, OUTPUT)
    assert sorted(found(text, verdict)) == sorted(
        ["mario.rossi@example.com", "333 1234567", VALID_IBAN]
    )


@pytest.mark.parametrize(
    "text",
    [
        "Ciao, come stai?",
        "Il convegno è nel 2026, il 12 ottobre alle 9:30",
        "Scrivi a mario.rossi chiocciola example punto com",
        "Ordine numero 1234 5678 9012 3456",
        "IBAN IT00X0542811101000000123456",
    ],
)
def test_text_without_valid_sensitive_data_is_allowed(text):
    verdict = make("flag").analyze(text, INPUT)
    assert verdict.action is Action.ALLOW
    assert verdict.spans == []


def test_iban_check():
    assert iban_is_valid(VALID_IBAN)
    assert iban_is_valid("IT60 X054 2811 1010 0000 0123 456")
    assert not iban_is_valid("IT61X0542811101000000123456")


def test_luhn_check():
    assert luhn_is_valid(VALID_CARD)
    assert luhn_is_valid("5555-5555-5555-4444")
    assert not luhn_is_valid("4111 1111 1111 1112")
