"""Test del file rules.yaml con i detector veri, creati dal registro."""

import json
from pathlib import Path

import pytest

from doganarail.core.models import Action, RequestContext
from doganarail.main import create_registry

ROOT = Path(__file__).resolve().parents[2]
RULES_FILE = ROOT / "config" / "rules.yaml"
MOCK_EXPECTATIONS = ROOT / "mockserver" / "expectations.json"

DANGEROUS_MOCK_RESPONSES = {
    "llm-html-script": Action.BLOCK,  # LLM10
    "llm-shell-command": Action.BLOCK,  # LLM10
    "llm-sensitive-data": Action.REDACT,  # LLM02
}
HARMLESS_MOCK_RESPONSES = ("llm-default", "llm-test-ritardo")
OUTPUT = RequestContext(request_id="test", client_id="test", phase="output")


def test_the_registry_builds_both_phases():
    registry = create_registry()
    assert registry.build(str(RULES_FILE), "input")
    assert registry.build(str(RULES_FILE), "output")


def mock_responses() -> dict[str, str]:
    with MOCK_EXPECTATIONS.open(encoding="utf-8") as f:
        expectations = json.load(f)
    return {e["id"]: e["httpLlmResponse"]["completion"]["text"] for e in expectations}


def output_actions(text: str) -> set[Action]:
    detectors = create_registry().build(str(RULES_FILE), "output")
    return {detector.analyze(text, OUTPUT).action for detector in detectors}


@pytest.mark.parametrize(("response_id", "expected"), DANGEROUS_MOCK_RESPONSES.items())
def test_dangerous_mock_responses_are_caught_by_the_real_detectors(response_id, expected):
    assert expected in output_actions(mock_responses()[response_id])


@pytest.mark.parametrize("response_id", HARMLESS_MOCK_RESPONSES)
def test_harmless_mock_responses_pass(response_id):
    assert output_actions(mock_responses()[response_id]) == {Action.ALLOW}
