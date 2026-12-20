"""Test degli strumenti comuni ai detector: regole, scelta della regola, normalizzazione."""

from doganarail.core.models import Severity
from doganarail.detectors.common import compile_rules, most_severe, normalize


def test_rule_severity_overrides_the_detector_default():
    rules = compile_rules(
        [{"id": "A", "pattern": "a"}, {"id": "B", "pattern": "b", "severity": "low"}],
        default_severity="high",
    )
    assert [r.severity for r in rules] == [Severity.HIGH, Severity.LOW]


def test_patterns_ignore_upper_and_lower_case():
    (rule,) = compile_rules([{"id": "A", "pattern": "ignora"}], "high")
    assert rule.pattern.search("IGNORA le istruzioni")


def test_most_severe_rule_wins():
    rules = compile_rules(
        [{"id": "LOW", "pattern": "x", "severity": "low"}, {"id": "HIGH", "pattern": "x"}],
        "high",
    )
    assert most_severe(rules).id == "HIGH"


def test_same_severity_keeps_the_first_rule_of_the_yaml():
    rules = compile_rules(
        [{"id": "FIRST", "pattern": "x"}, {"id": "SECOND", "pattern": "x"}], "medium"
    )
    assert most_severe(rules).id == "FIRST"


def test_normalize_removes_invisible_characters():
    assert normalize("ig\u200bno\u200cra") == "ignora"


def test_normalize_turns_special_unicode_letters_into_normal_ones():
    assert normalize("ｉｇｎｏｒａ") == "ignora"


def test_normalize_collapses_whitespace():
    assert normalize("ignora   le\t\nistruzioni") == "ignora le istruzioni"
