"""Test dei decoratori (DetectorDecorator, TimeoutDecorator, ErrorHandlingDecorator)."""

import threading
import time

import pytest

from doganarail.core.decorators import (
    DetectorDecorator,
    ErrorHandlingDecorator,
    TimeoutDecorator,
)
from doganarail.core.detector import Detector
from doganarail.core.engine import DecisionEngine
from doganarail.core.failure import AllowPolicy, BlockPolicy
from doganarail.core.llm_client import LLMClient
from doganarail.core.models import Action, RequestContext, Verdict
from doganarail.core.pipeline import PipelineOrchestrator

CONTEXT = RequestContext(request_id="req-1", client_id="client-a", phase="input")


class OkDetector(Detector):
    def __init__(self) -> None:
        self.received: list[tuple[str, RequestContext]] = []

    def analyze(self, text: str, context: RequestContext) -> Verdict:
        self.received.append((text, context))
        return Verdict(detector="ok", action="allow")


class BrokenDetector(Detector):
    def analyze(self, text: str, context: RequestContext) -> Verdict:
        raise ValueError(f"guasto analizzando: {text}")


class SlowDetector(Detector):
    """Resta bloccato finché il test non lo libera (o al massimo per 2 secondi)."""

    def __init__(self) -> None:
        self.release = threading.Event()

    def analyze(self, text: str, context: RequestContext) -> Verdict:
        self.release.wait(timeout=2)
        return Verdict(detector="slow", action="allow")


class NoLLMClient(LLMClient):
    def send(self, prompt: str) -> str:
        return "risposta"


def pipeline_with(input_detectors: list[Detector], output_detectors: list[Detector]):
    return PipelineOrchestrator(input_detectors, output_detectors, DecisionEngine(), NoLLMClient())


def test_abstract_decorator_cannot_be_instantiated():
    with pytest.raises(TypeError):
        DetectorDecorator(OkDetector())


def test_decorators_are_detectors():
    decorated = ErrorHandlingDecorator(OkDetector(), BlockPolicy("ok"))
    assert isinstance(decorated, Detector)


def test_timeout_decorator_passes_through_a_fast_detector():
    inner = OkDetector()
    verdict = TimeoutDecorator(inner, timeout_ms=500).analyze("ciao", CONTEXT)
    assert verdict.action is Action.ALLOW
    assert inner.received == [("ciao", CONTEXT)]


def test_timeout_decorator_turns_a_slow_detector_into_an_error():
    slow = SlowDetector()
    decorator = TimeoutDecorator(slow, timeout_ms=50)
    start = time.perf_counter()
    with pytest.raises(TimeoutError):
        decorator.analyze("ciao", CONTEXT)
    elapsed = time.perf_counter() - start
    slow.release.set()
    assert elapsed < 0.5


def test_timeout_decorator_lets_detector_errors_through():
    with pytest.raises(ValueError):
        TimeoutDecorator(BrokenDetector(), timeout_ms=500).analyze("ciao", CONTEXT)


def test_timeout_must_be_positive():
    with pytest.raises(ValueError):
        TimeoutDecorator(OkDetector(), timeout_ms=0)


def test_error_handling_passes_through_a_working_detector():
    verdict = ErrorHandlingDecorator(OkDetector(), BlockPolicy("ok")).analyze("ciao", CONTEXT)
    assert verdict.action is Action.ALLOW
    assert verdict.error is None


def test_error_with_block_policy_becomes_a_block_verdict():
    decorated = ErrorHandlingDecorator(BrokenDetector(), BlockPolicy("broken"))
    verdict = decorated.analyze("mario.rossi@example.com", CONTEXT)
    assert verdict.action is Action.BLOCK
    assert verdict.detector == "broken"
    assert verdict.error == "ValueError"
    assert "example.com" not in verdict.model_dump_json()


def test_error_with_allow_policy_becomes_a_flag_verdict():
    decorated = ErrorHandlingDecorator(BrokenDetector(), AllowPolicy("broken"))
    verdict = decorated.analyze("ciao", CONTEXT)
    assert verdict.action is Action.FLAG
    assert verdict.error == "ValueError"


def test_set_policy_changes_the_strategy():
    decorated = ErrorHandlingDecorator(BrokenDetector(), BlockPolicy("broken"))
    decorated.setPolicy(AllowPolicy("broken"))
    assert decorated.analyze("ciao", CONTEXT).action is Action.FLAG


def protected(detector: Detector, policy, timeout_ms: int = 50) -> Detector:
    return ErrorHandlingDecorator(TimeoutDecorator(detector, timeout_ms), policy)


def test_composed_decorators_turn_a_timeout_into_a_block_verdict():
    slow = SlowDetector()
    verdict = protected(slow, BlockPolicy("slow")).analyze("ciao", CONTEXT)
    slow.release.set()
    assert verdict.action is Action.BLOCK
    assert verdict.error == "timeout"


def test_composed_decorators_turn_an_exception_into_a_verdict():
    verdict = protected(BrokenDetector(), BlockPolicy("broken")).analyze("ciao", CONTEXT)
    assert verdict.action is Action.BLOCK
    assert verdict.error == "ValueError"


def test_pipeline_keeps_working_when_a_detector_fails():
    after = OkDetector()
    pipeline = pipeline_with(
        [
            protected(OkDetector(), BlockPolicy("ok")),
            protected(BrokenDetector(), BlockPolicy("broken")),
            protected(after, BlockPolicy("after")),
        ],
        [OkDetector()],
    )
    verdicts = pipeline.run("ciao", CONTEXT)
    assert [v.action for v in verdicts] == [Action.ALLOW, Action.BLOCK]
    assert verdicts[-1].error == "ValueError"
    assert after.received == []


def test_output_pipeline_with_allow_policy_continues_after_a_failure():
    after = OkDetector()
    output_context = CONTEXT.model_copy(update={"phase": "output"})
    pipeline = pipeline_with(
        [OkDetector()],
        [
            protected(BrokenDetector(), AllowPolicy("broken")),
            protected(after, AllowPolicy("after")),
        ],
    )
    verdicts = pipeline.run("risposta", output_context)
    assert [v.action for v in verdicts] == [Action.FLAG, Action.ALLOW]
    assert len(after.received) == 1


def test_failure_in_input_refuses_the_request_with_an_error_event():
    decision = pipeline_with(
        [protected(BrokenDetector(), BlockPolicy("broken"))], [OkDetector()]
    ).process("ciao", CONTEXT)
    assert decision.action is Action.BLOCK
    assert decision.event.phase == "input"
    assert decision.event.error == "broken: ValueError"
