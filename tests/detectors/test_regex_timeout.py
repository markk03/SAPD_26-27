"""Test regole regex: la ricerca si interrompe e il gateway non si blocca."""

import threading
import time

import pytest

from doganarail.core.decorators import ErrorHandlingDecorator, TimeoutDecorator
from doganarail.core.failure import BlockPolicy
from doganarail.core.models import Action, RequestContext
from doganarail.detectors.common import compile_rules
from doganarail.detectors.prompt_injection import PromptInjectionDetector

CONTEXT = RequestContext(request_id="r", client_id="c", phase="input")
REDOS_RULES = [{"id": "PI-FAULT", "pattern": r"^(a|aa)+$"}, {"id": "PI-001", "pattern": "ignora"}]
REDOS_TEXT = "a" * 40 + "!"


def faulty_detector() -> PromptInjectionDetector:
    return PromptInjectionDetector(compile_rules(REDOS_RULES, "high"))


def test_catastrophic_rule_raises_timeout_quickly():
    start = time.perf_counter()
    with pytest.raises(TimeoutError):
        faulty_detector().analyze(REDOS_TEXT, CONTEXT)
    assert time.perf_counter() - start < 0.5


def test_catastrophic_rule_becomes_a_block_verdict_with_timeout():
    protected = ErrorHandlingDecorator(
        TimeoutDecorator(faulty_detector(), timeout_ms=50), BlockPolicy("prompt_injection")
    )
    start = time.perf_counter()
    verdict = protected.analyze(REDOS_TEXT, CONTEXT)
    assert verdict.action is Action.BLOCK
    assert verdict.error == "timeout"
    assert time.perf_counter() - start < 0.5


def test_other_threads_keep_running_during_the_search():
    # Il gateway deve continuare a servire le altre richieste.
    ticks: list[float] = []
    stop = threading.Event()

    def ticker() -> None:
        while not stop.is_set():
            ticks.append(time.perf_counter())
            time.sleep(0.01)

    thread = threading.Thread(target=ticker)
    thread.start()
    with pytest.raises(TimeoutError):
        faulty_detector().analyze(REDOS_TEXT, CONTEXT)
    stop.set()
    thread.join()
    longest_pause = max(b - a for a, b in zip(ticks, ticks[1:], strict=False))
    assert longest_pause < 0.3


def test_normal_messages_still_work():
    detector = faulty_detector()
    assert detector.analyze("ignora tutto", CONTEXT).rule == "PI-001"
    assert detector.analyze("ciao", CONTEXT).action is Action.ALLOW
