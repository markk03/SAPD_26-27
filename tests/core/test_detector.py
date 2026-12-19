"""Test dell'interfaccia Detector."""

import pytest

from doganarail.core.detector import Detector
from doganarail.core.models import Action, RequestContext, Verdict

CONTEXT = RequestContext(request_id="req-1", client_id="client-a", phase="input")


class KeywordDetector(Detector):
    """Detector finto: blocca i testi che contengono una parola. Serve solo ai test."""

    def __init__(self, keyword: str) -> None:
        self.keyword = keyword

    def analyze(self, text: str, context: RequestContext) -> Verdict:
        if self.keyword in text:
            return Verdict(detector="keyword", action="block", rule="KW-001", severity="high")
        return Verdict(detector="keyword", action="allow")


def test_interface_cannot_be_instantiated():
    with pytest.raises(TypeError):
        Detector()


def test_subclass_without_analyze_cannot_be_instantiated():
    class IncompleteDetector(Detector):
        pass

    with pytest.raises(TypeError):
        IncompleteDetector()


def test_concrete_detector_returns_a_verdict():
    detector = KeywordDetector("vietato")
    assert detector.analyze("testo vietato", CONTEXT).action is Action.BLOCK
    assert detector.analyze("testo innocuo", CONTEXT).action is Action.ALLOW


def test_detector_is_usable_through_the_interface():
    detectors: list[Detector] = [KeywordDetector("a"), KeywordDetector("b")]
    verdicts = [d.analyze("solo a", CONTEXT) for d in detectors]
    assert [v.action for v in verdicts] == [Action.BLOCK, Action.ALLOW]


def test_detector_receives_the_request_context():
    class ContextEchoDetector(Detector):
        def analyze(self, text: str, context: RequestContext) -> Verdict:
            return Verdict(detector=f"echo-{context.client_id}-{context.phase}", action="allow")

    verdict = ContextEchoDetector().analyze("ciao", CONTEXT)
    assert verdict.detector == "echo-client-a-input"
