"""Test del PipelineOrchestrator."""

import pytest

from doganarail.core.detector import Detector
from doganarail.core.models import Action, RequestContext, Verdict
from doganarail.core.pipeline import PipelineOrchestrator

CONTEXT = RequestContext(request_id="req-1", client_id="client-a", phase="input")


class FixedDetector(Detector):
    """Detector finto: restituisce sempre la stessa azione e registra le chiamate."""

    def __init__(self, name: str, action: str = "allow") -> None:
        self.name = name
        self.action = Action(action)
        self.calls: list[tuple[str, RequestContext]] = []

    def analyze(self, text: str, context: RequestContext) -> Verdict:
        self.calls.append((text, context))
        if self.action is Action.ALLOW:
            return Verdict(detector=self.name, action=self.action)
        return Verdict(
            detector=self.name, action=self.action, rule=f"{self.name}-001", severity="high"
        )


def test_detectors_run_in_the_given_order():
    a, b, c = FixedDetector("a"), FixedDetector("b"), FixedDetector("c")
    verdicts = PipelineOrchestrator([a, b, c]).run("ciao", CONTEXT)
    assert [v.detector for v in verdicts] == ["a", "b", "c"]


def test_every_detector_receives_text_and_context():
    a, b = FixedDetector("a"), FixedDetector("b")
    PipelineOrchestrator([a, b]).run("ciao", CONTEXT)
    assert a.calls == [("ciao", CONTEXT)]
    assert b.calls == [("ciao", CONTEXT)]


def test_pipeline_stops_at_the_first_block():
    first = FixedDetector("first")
    blocker = FixedDetector("blocker", "block")
    skipped = FixedDetector("skipped")
    verdicts = PipelineOrchestrator([first, blocker, skipped]).run("ciao", CONTEXT)

    assert [v.detector for v in verdicts] == ["first", "blocker"]
    assert verdicts[-1].action is Action.BLOCK
    assert skipped.calls == []  # il detector dopo il blocco non viene eseguito


def test_block_as_first_detector_skips_all_the_others():
    blocker = FixedDetector("blocker", "block")
    others = [FixedDetector("x"), FixedDetector("y")]
    verdicts = PipelineOrchestrator([blocker, *others]).run("ciao", CONTEXT)
    assert len(verdicts) == 1
    assert all(d.calls == [] for d in others)


@pytest.mark.parametrize("action", ["flag", "redact"])
def test_flag_and_redact_do_not_stop_the_pipeline(action):
    detectors = [FixedDetector("a", action), FixedDetector("b")]
    verdicts = PipelineOrchestrator(detectors).run("ciao", CONTEXT)
    assert len(verdicts) == 2


def test_set_detectors_replaces_the_pipeline():
    pipeline = PipelineOrchestrator([FixedDetector("old")])
    pipeline.setDetectors([FixedDetector("new1"), FixedDetector("new2")])
    verdicts = pipeline.run("ciao", CONTEXT)
    assert [v.detector for v in verdicts] == ["new1", "new2"]


def test_empty_pipeline_is_rejected():
    with pytest.raises(ValueError):
        PipelineOrchestrator([])
    pipeline = PipelineOrchestrator([FixedDetector("a")])
    with pytest.raises(ValueError):
        pipeline.setDetectors([])


def test_changing_the_original_list_does_not_change_the_pipeline():
    detectors = [FixedDetector("a")]
    pipeline = PipelineOrchestrator(detectors)
    detectors.append(FixedDetector("added-later"))
    assert [v.detector for v in pipeline.run("ciao", CONTEXT)] == ["a"]


def test_detector_errors_are_not_hidden_by_the_orchestrator():
    # La gestione dei guasti spetta ai decoratori (ErrorHandlingDecorator), non
    # all'orchestratore: senza decoratori l'errore arriva al chiamante.
    class BrokenDetector(Detector):
        def analyze(self, text: str, context: RequestContext) -> Verdict:
            raise RuntimeError("guasto")

    with pytest.raises(RuntimeError):
        PipelineOrchestrator([BrokenDetector()]).run("ciao", CONTEXT)
