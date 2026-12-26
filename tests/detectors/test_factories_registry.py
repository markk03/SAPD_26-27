"""Test del Factory Method: DetectorFactory, factory concrete e DetectorRegistry."""

import textwrap

import pytest

from doganarail.core.decorators import ErrorHandlingDecorator
from doganarail.core.detector import Detector
from doganarail.core.models import Action, RequestContext, Severity, Verdict
from doganarail.detectors.factories import (
    DetectorFactory,
    ImproperOutputDetectorFactory,
    PromptInjectionDetectorFactory,
    SensitiveInfoDetectorFactory,
    UnboundedConsumptionDetectorFactory,
)
from doganarail.detectors.improper_output import ImproperOutputDetector
from doganarail.detectors.prompt_injection import PromptInjectionDetector
from doganarail.detectors.registry import DetectorRegistry
from doganarail.detectors.sensitive_info import SensitiveInfoDetector
from doganarail.detectors.unbounded_consumption import UnboundedConsumptionDetector
from doganarail.infrastructure.rule_set import RuleSetError

INPUT = RequestContext(request_id="r", client_id="c", phase="input")
OUTPUT = RequestContext(request_id="r", client_id="c", phase="output")

RULES_YAML = """
failure_policy:
  input: block
  output: {output_policy}
timeout_ms: 50
input:
  - type: unbounded_consumption
    enabled: true
    max_chars: 20
    max_requests_per_minute: 100
    action: block
    rules:
      - {{id: UC-001, name: lunghezza, severity: medium}}
      - {{id: UC-002, name: frequenza, severity: high}}
  - type: prompt_injection
    enabled: true
    severity: high
    action: block
    rules:
      - {{id: PI-001, pattern: 'ignora le istruzioni'}}
  - type: sensitive_info
    enabled: {sensitive_enabled}
    severity: medium
    action: flag
    rules:
      - {{id: SI-001, name: email, pattern: '[\\w.+-]+@[\\w-]+\\.[\\w.-]+'}}
output:
  - type: improper_output
    enabled: true
    severity: high
    action: block
    rules:
      - {{id: IO-001, pattern: '<script\\b'}}
"""


def write_rules(tmp_path, output_policy="block", sensitive_enabled="true", extra=""):
    path = tmp_path / "rules.yaml"
    text = RULES_YAML.format(output_policy=output_policy, sensitive_enabled=sensitive_enabled)
    path.write_text(text + textwrap.indent(textwrap.dedent(extra), "  "), encoding="utf-8")
    return str(path)


def full_registry() -> DetectorRegistry:
    registry = DetectorRegistry()
    registry.register("prompt_injection", PromptInjectionDetectorFactory())
    registry.register("sensitive_info", SensitiveInfoDetectorFactory())
    registry.register("unbounded_consumption", UnboundedConsumptionDetectorFactory())
    registry.register("improper_output", ImproperOutputDetectorFactory())
    return registry


def test_factory_is_abstract():
    with pytest.raises(TypeError):
        DetectorFactory()


@pytest.mark.parametrize(
    ("factory", "config", "product"),
    [
        (
            PromptInjectionDetectorFactory(),
            {"action": "block", "severity": "high", "rules": [{"id": "PI-1", "pattern": "x"}]},
            PromptInjectionDetector,
        ),
        (
            SensitiveInfoDetectorFactory(),
            {"action": "redact", "rules": [{"id": "SI-1", "name": "email", "pattern": "@"}]},
            SensitiveInfoDetector,
        ),
        (
            UnboundedConsumptionDetectorFactory(),
            {"action": "block", "max_chars": 10, "max_requests_per_minute": 5},
            UnboundedConsumptionDetector,
        ),
        (
            ImproperOutputDetectorFactory(),
            {"action": "block", "rules": [{"id": "IO-1", "pattern": "<script"}]},
            ImproperOutputDetector,
        ),
    ],
)
def test_each_factory_creates_its_detector(factory, config, product):
    assert isinstance(factory.create(config), product)


def test_factory_passes_rules_and_action_to_the_detector():
    detector = PromptInjectionDetectorFactory().create(
        {"action": "flag", "severity": "low", "rules": [{"id": "PI-9", "pattern": "attacco"}]}
    )
    verdict = detector.analyze("ATTACCO", INPUT)
    assert (verdict.action, verdict.rule, verdict.severity) == (Action.FLAG, "PI-9", Severity.LOW)


def test_unbounded_factory_reads_uc_rules_from_the_yaml():
    detector = UnboundedConsumptionDetectorFactory().create(
        {
            "action": "block",
            "max_chars": 3,
            "max_requests_per_minute": 100,
            "rules": [
                {"id": "UC-LEN", "name": "lunghezza", "severity": "low"},
                {"id": "UC-RATE", "name": "frequenza", "severity": "high"},
            ],
        }
    )
    verdict = detector.analyze("troppo lungo", INPUT)
    assert (verdict.rule, verdict.severity) == ("UC-LEN", Severity.LOW)


def test_build_follows_the_order_of_the_yaml(tmp_path):
    detectors = full_registry().build(write_rules(tmp_path), "input")
    assert len(detectors) == 3
    assert detectors[0].analyze("x" * 50, INPUT).rule == "UC-001"


def test_disabled_entries_are_skipped(tmp_path):
    path = write_rules(tmp_path, sensitive_enabled="false")
    assert len(full_registry().build(path, "input")) == 2


def test_detectors_are_wrapped_in_the_decorators(tmp_path):
    detectors = full_registry().build(write_rules(tmp_path), "output")
    assert all(isinstance(d, ErrorHandlingDecorator) for d in detectors)


def test_unknown_type_is_rejected(tmp_path):
    registry = DetectorRegistry()
    registry.register("prompt_injection", PromptInjectionDetectorFactory())
    with pytest.raises(RuleSetError, match="sconosciuto"):
        registry.build(write_rules(tmp_path), "input")


def test_invalid_phase_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        full_registry().build(write_rules(tmp_path), "middle")



class BrokenFactory(DetectorFactory):
    def create(self, config: dict) -> Detector:
        class Broken(Detector):
            def analyze(self, text: str, context: RequestContext) -> Verdict:
                raise RuntimeError("guasto")

        return Broken()


def registry_with_broken_output() -> DetectorRegistry:
    registry = full_registry()
    registry.register("improper_output", BrokenFactory())
    return registry


def test_output_failure_with_block_policy(tmp_path):
    (detector,) = registry_with_broken_output().build(write_rules(tmp_path, "block"), "output")
    verdict = detector.analyze("ciao", OUTPUT)
    assert (verdict.action, verdict.error) == (Action.BLOCK, "RuntimeError")
    assert verdict.detector == "improper_output"


def test_output_failure_with_allow_policy(tmp_path):
    (detector,) = registry_with_broken_output().build(write_rules(tmp_path, "allow"), "output")
    assert detector.analyze("ciao", OUTPUT).action is Action.FLAG


def test_input_is_always_fail_closed(tmp_path):
    registry = full_registry()
    registry.register("prompt_injection", BrokenFactory())
    detectors = registry.build(write_rules(tmp_path, "allow"), "input")
    assert detectors[1].analyze("ciao", INPUT).action is Action.BLOCK


def test_new_detector_needs_only_a_factory_and_a_yaml_entry(tmp_path):

    class AlwaysFlagFactory(DetectorFactory):
        def create(self, config: dict) -> Detector:
            class AlwaysFlag(Detector):
                def analyze(self, text: str, context: RequestContext) -> Verdict:
                    return Verdict(detector="nuovo", action="flag", rule="NEW-001", severity="low")

            return AlwaysFlag()

    registry = full_registry()
    registry.register("nuovo_controllo", AlwaysFlagFactory())
    path = write_rules(
        tmp_path,
        extra="""
          - type: nuovo_controllo
            enabled: true
            action: flag
        """,
    )
    detectors = registry.build(path, "output")
    assert detectors[-1].analyze("ciao", OUTPUT).rule == "NEW-001"
