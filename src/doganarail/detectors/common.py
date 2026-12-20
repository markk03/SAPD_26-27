"""Strumenti comuni ai detector.
- Rule: una regola del file YAML già pronta all'uso.
- compile_rules: trasforma le regole del file YAML in oggetti Rule.
- most_severe: sceglie la regola da mettere nel campo rule del verdetto.
- normalize: prepara il testo per LLM01 e LLM10.
"""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass

from doganarail.core.models import Severity


@dataclass(frozen=True)
class Rule:
    id: str
    pattern: re.Pattern[str]
    severity: Severity
    name: str | None = None


def compile_rules(configs: Iterable[dict], default_severity: Severity | str) -> list[Rule]:
    """Crea le regole dal file YAML."""
    return [
        Rule(
            id=config["id"],
            pattern=re.compile(config["pattern"], re.IGNORECASE),
            severity=Severity(config.get("severity", default_severity)),
            name=config.get("name"),
        )
        for config in configs
    ]


def most_severe(rules: list[Rule]) -> Rule:
    """La regola più grave; a parità di severità la prima nell'ordine del file YAML."""
    return max(rules, key=lambda rule: rule.severity.rank)


_WHITESPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Porta il testo a una forma standard prima del confronto con le regole."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    return _WHITESPACE.sub(" ", text)
