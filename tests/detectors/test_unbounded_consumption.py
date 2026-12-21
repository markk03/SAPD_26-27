"""Test di UnboundedConsumptionDetector (LLM06): lunghezza e frequenza."""

import threading

import pytest

from doganarail.core.detector import Detector
from doganarail.core.models import Action, RequestContext, Severity
from doganarail.detectors.unbounded_consumption import UnboundedConsumptionDetector


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def context(client: str = "client-a") -> RequestContext:
    return RequestContext(request_id="req", client_id=client, phase="input")


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


def make(clock, max_chars: int = 100, per_minute: int = 3) -> UnboundedConsumptionDetector:
    return UnboundedConsumptionDetector(max_chars, per_minute, action="block", clock=clock)


def test_is_a_detector(clock):
    assert isinstance(make(clock), Detector)


def test_short_message_is_allowed(clock):
    verdict = make(clock).analyze("Ciao", context())
    assert verdict.action is Action.ALLOW


def test_message_at_the_limit_is_allowed(clock):
    assert make(clock, max_chars=10).analyze("x" * 10, context()).action is Action.ALLOW


def test_too_long_message_is_blocked_with_uc001(clock):
    verdict = make(clock, max_chars=10).analyze("x" * 11, context())
    assert verdict.action is Action.BLOCK
    assert verdict.rule == "UC-001"
    assert verdict.severity is Severity.MEDIUM
    assert verdict.detector == "unbounded_consumption"


def test_requests_within_the_limit_are_allowed(clock):
    detector = make(clock, per_minute=3)
    assert all(detector.analyze("ciao", context()).action is Action.ALLOW for _ in range(3))


def test_request_over_the_limit_is_blocked_with_uc002(clock):
    detector = make(clock, per_minute=3)
    for _ in range(3):
        detector.analyze("ciao", context())
    verdict = detector.analyze("ciao", context())
    assert verdict.action is Action.BLOCK
    assert verdict.rule == "UC-002"
    assert verdict.severity is Severity.HIGH


def test_clients_are_counted_separately(clock):
    detector = make(clock, per_minute=1)
    assert detector.analyze("ciao", context("a")).action is Action.ALLOW
    assert detector.analyze("ciao", context("b")).action is Action.ALLOW
    assert detector.analyze("ciao", context("a")).action is Action.BLOCK


def test_the_window_lasts_60_seconds(clock):
    detector = make(clock, per_minute=1)
    detector.analyze("ciao", context())
    clock.now += 59
    assert detector.analyze("ciao", context()).action is Action.BLOCK
    clock.now += 61
    assert detector.analyze("ciao", context()).action is Action.ALLOW


def test_rejected_long_messages_still_count(clock):
    detector = make(clock, max_chars=10, per_minute=2)
    detector.analyze("x" * 50, context())
    detector.analyze("x" * 50, context())
    verdict = detector.analyze("ciao", context())  # corta, ma è la terza
    assert verdict.rule == "UC-002"


def test_both_violations_report_the_most_severe(clock):
    detector = make(clock, max_chars=10, per_minute=1)
    detector.analyze("ciao", context())
    verdict = detector.analyze("x" * 50, context())
    assert verdict.rule == "UC-002"


def test_invalid_limits_are_rejected(clock):
    with pytest.raises(ValueError):
        make(clock, max_chars=0)


def test_counting_is_safe_with_concurrent_requests():
    detector = UnboundedConsumptionDetector(max_chars=100, max_requests_per_minute=1000)
    threads = [
        threading.Thread(target=lambda: [detector.analyze("ciao", context()) for _ in range(50)])
        for _ in range(8)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert detector._count_request("client-a") == 401
