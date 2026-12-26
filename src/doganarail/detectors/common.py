"""Strumenti comuni ai detector.
- Rule: una regola del file YAML già pronta all'uso.
- compile_rules: trasforma le regole del file YAML in oggetti Rule.
- most_severe: sceglie la regola da mettere nel campo rule del verdetto.
- choose: sceglie azione e regola del verdetto quando scattano più regole.
- normalize: prepara il testo per LLM01 e LLM10.
"""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass

from doganarail.core.models import Action, Severity


@dataclass(frozen=True)
class Rule:
    id: str
    pattern: re.Pattern[str]
    severity: Severity
    name: str | None = None
    action: Action | None = None


def compile_rules(configs: Iterable[dict], default_severity: Severity | str) -> list[Rule]:
    """Crea le regole dal file YAML."""
    return [
        Rule(
            id=config["id"],
            pattern=re.compile(config["pattern"], re.IGNORECASE),
            severity=Severity(config.get("severity", default_severity)),
            name=config.get("name"),
            action=Action(config["action"]) if "action" in config else None,
        )
        for config in configs
    ]


def most_severe(rules: list[Rule]) -> Rule:
    """La regola più grave; a parità di severità la prima nell'ordine del file YAML."""
    return max(rules, key=lambda rule: rule.severity.rank)

def choose(rules: list[Rule], default_action: Action) -> tuple[Action, Rule]:
    """Azione e regola del verdetto quando scattano più regole.
    L'azione è la più grave tra quelle delle regole scattate; la regola è la più grave
    tra quelle che hanno quell'azione.
    """
    action = max((rule.action or default_action for rule in rules), key=lambda a: a.rank)
    return action, most_severe([r for r in rules if (r.action or default_action) is action])

_WHITESPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Porta il testo a una forma standard prima del confronto con le regole."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    return _WHITESPACE.sub(" ", text)
