"""Controlli sulla struttura di config/rules.yaml e sul suo lettore (rule_set.py)."""

import re
from pathlib import Path

import pytest

from doganarail.infrastructure.rule_set import RuleSetError, load_rule_set

ROOT = Path(__file__).resolve().parents[2]
RULES_FILE = ROOT / "config" / "rules.yaml"

KNOWN_TYPES = {"prompt_injection", "sensitive_info", "unbounded_consumption", "improper_output"}
ACTIONS = {"allow", "flag", "redact", "block"}
SEVERITIES = {"low", "medium", "high"}


@pytest.fixture(scope="module")
def config() -> dict:
    return load_rule_set(RULES_FILE)


def all_entries(config: dict):
    for phase in ("input", "output"):
        for entry in config[phase]:
            yield phase, entry

def test_input_failure_policy_is_fail_closed(config):
    assert config["failure_policy"]["input"] == "block"
    assert config["failure_policy"]["output"] in {"block", "allow"}


def test_timeout_is_positive(config):
    assert config["timeout_ms"] > 0


def test_entries_have_known_type_and_action(config):
    for _, entry in all_entries(config):
        assert entry["type"] in KNOWN_TYPES
        assert entry["action"] in ACTIONS
        assert isinstance(entry["enabled"], bool)


def test_every_rule_has_a_valid_severity(config):
    for _, entry in all_entries(config):
        for rule in entry.get("rules", []):
            assert rule.get("severity", entry.get("severity")) in SEVERITIES, rule["id"]


def test_rule_actions_are_valid(config):
    for phase in ("input", "output"):
        for entry in config[phase]:
            for rule in entry.get("rules", []):
                assert rule.get("action", entry["action"]) in ACTIONS, rule["id"]


def test_every_pattern_compiles(config):
    for _, entry in all_entries(config):
        for rule in entry.get("rules", []):
            if "pattern" in rule:
                re.compile(rule["pattern"], re.IGNORECASE)


def test_rule_ids_are_unique_within_each_entry(config):
    for _, entry in all_entries(config):
        ids = [rule["id"] for rule in entry.get("rules", [])]
        assert len(ids) == len(set(ids))


def test_unbounded_consumption_has_uc001_and_uc002(config):
    (entry,) = [e for e in config["input"] if e["type"] == "unbounded_consumption"]
    rules = {rule["name"]: rule for rule in entry["rules"]}
    assert rules["lunghezza"]["id"] == "UC-001"
    assert rules["frequenza"]["id"] == "UC-002"


def test_unbounded_consumption_is_only_in_input(config):
    assert all(e["type"] != "unbounded_consumption" for e in config["output"])


def test_fastest_check_runs_first(config):
    assert config["input"][0]["type"] == "unbounded_consumption"


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("- solo una lista", "dizionario"),
        ("input: []\n", "output"),
        ("input: []\noutput: []\nfailure_policy:\n  input: allow\n", "deve essere 'block'"),
        ("input: []\noutput: []\nfailure_policy:\n  output: ignora\n", "output"),
        ("input: [\n", "Impossibile leggere"),
    ],
)
def test_invalid_rule_sets_are_rejected_at_startup(tmp_path, content, message):
    bad_file = tmp_path / "rules.yaml"
    bad_file.write_text(content, encoding="utf-8")
    with pytest.raises(RuleSetError, match=message):
        load_rule_set(bad_file)


def test_missing_file_is_rejected(tmp_path):
    with pytest.raises(RuleSetError):
        load_rule_set(tmp_path / "non_esiste.yaml")
