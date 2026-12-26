"""Azione per regola: una regola può avere un'azione diversa da quella del detector."""

import pytest

from doganarail.core.models import Action, RequestContext
from doganarail.detectors.common import choose, compile_rules
from doganarail.detectors.improper_output import ImproperOutputDetector
from doganarail.detectors.prompt_injection import PromptInjectionDetector
from doganarail.detectors.sensitive_info import SensitiveInfoDetector

INPUT = RequestContext(request_id="test", client_id="test", phase="input")

RULES = compile_rules(
    [
        {"id": "R-1", "pattern": "forte"},
        {"id": "R-2", "pattern": "debole", "action": "flag"},
    ],
    "high",
)


def test_rule_without_action_uses_the_detector_action():
    assert RULES[0].action is None
    assert RULES[1].action is Action.FLAG


def test_choose_takes_the_most_severe_action():
    assert choose(RULES, Action.BLOCK) == (Action.BLOCK, RULES[0])
    assert choose([RULES[1]], Action.BLOCK) == (Action.FLAG, RULES[1])


def test_weak_rule_only_flags():
    verdict = PromptInjectionDetector(RULES).analyze("una frase debole", INPUT)
    assert (verdict.action, verdict.rule) == (Action.FLAG, "R-2")


def test_strong_rule_still_blocks_when_both_match():
    verdict = PromptInjectionDetector(RULES).analyze("debole ma anche forte", INPUT)
    assert (verdict.action, verdict.rule) == (Action.BLOCK, "R-1")


def test_credential_is_redacted_even_if_the_detector_only_flags():
    rules = compile_rules(
        [
            {"id": "SI-001", "pattern": r"\w+@\w+\.it"},
            {"id": "SI-012", "pattern": r"AKIA[0-9A-Z]{16}", "action": "redact"},
        ],
        "medium",
    )
    detector = SensitiveInfoDetector(rules, action="flag")
    assert detector.analyze("scrivi a a@b.it", INPUT).action is Action.FLAG
    verdict = detector.analyze("chiave AKIAABCDEFGHIJKLMNOP", INPUT)
    assert (verdict.action, verdict.rule) == (Action.REDACT, "SI-012")


def test_improper_output_rejects_redact_also_on_a_single_rule():
    rules = compile_rules([{"id": "IO-1", "pattern": "x", "action": "redact"}], "high")
    with pytest.raises(ValueError):
        ImproperOutputDetector(rules)
