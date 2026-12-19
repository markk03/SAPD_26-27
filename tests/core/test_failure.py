"""Test delle politiche di guasto (FailurePolicy, BlockPolicy, AllowPolicy)."""

import concurrent.futures

import pytest

from doganarail.core.failure import AllowPolicy, BlockPolicy, FailurePolicy, describe_error
from doganarail.core.models import Action


def test_interface_cannot_be_instantiated():
    with pytest.raises(TypeError):
        FailurePolicy("prompt_injection")


def test_block_policy_rejects_and_reports_the_error():
    verdict = BlockPolicy("prompt_injection").onFailure(ValueError("regex rotta"))
    assert verdict.action is Action.BLOCK
    assert verdict.detector == "prompt_injection"
    assert verdict.error == "ValueError"


def test_allow_policy_lets_through_but_flags_as_unchecked():
    verdict = AllowPolicy("improper_output").onFailure(RuntimeError("guasto"))
    assert verdict.action is Action.FLAG
    assert verdict.detector == "improper_output"
    assert verdict.error == "RuntimeError"


@pytest.mark.parametrize("policy_class", [BlockPolicy, AllowPolicy])
def test_failure_verdicts_have_no_rule_and_no_spans(policy_class):
    verdict = policy_class("sensitive_info").onFailure(RuntimeError())
    assert verdict.rule is None
    assert verdict.spans == []


def test_timeout_is_described_as_timeout():
    assert describe_error(TimeoutError()) == "timeout"
    assert describe_error(concurrent.futures.TimeoutError()) == "timeout"


def test_error_message_never_ends_up_in_the_verdict():
    error = ValueError("testo con mario.rossi@example.com")
    verdict = BlockPolicy("sensitive_info").onFailure(error)
    assert "example.com" not in verdict.model_dump_json()


def test_policies_are_interchangeable_through_the_interface():
    policies: list[FailurePolicy] = [BlockPolicy("x"), AllowPolicy("x")]
    actions = [p.onFailure(RuntimeError()).action for p in policies]
    assert actions == [Action.BLOCK, Action.FLAG]
