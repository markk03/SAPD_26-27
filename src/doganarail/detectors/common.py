"""Strumenti comuni ai detector.
- Rule: una regola del file YAML già pronta all'uso.
- compile_rules: trasforma le regole del file YAML in oggetti Rule.
- most_severe: sceglie la regola da mettere nel campo rule del verdetto.
- choose: sceglie azione e regola del verdetto quando scattano più regole.
- normalize: prepara il testo per LLM01 e LLM10.
"""

import re
import unicodedata
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

import regex

from doganarail.core.models import Action, Severity

REGEX_TIMEOUT_S = 0.05  # tempo massimo di una singola ricerca


@dataclass(frozen=True)
class Rule:
    id: str
    pattern: regex.Pattern
    severity: Severity
    name: str | None = None
    action: Action | None = None

    def search(self, text: str) -> regex.Match | None:
        """Cerca la regola nel testo; oltre REGEX_TIMEOUT_S solleva TimeoutError."""
        return self.pattern.search(text, timeout=REGEX_TIMEOUT_S, concurrent=True)

    def finditer(self, text: str) -> Iterator[regex.Match]:
        """Tutte le occorrenze della regola; oltre REGEX_TIMEOUT_S solleva TimeoutError."""
        return self.pattern.finditer(text, timeout=REGEX_TIMEOUT_S, concurrent=True)


def compile_rules(configs: Iterable[dict], default_severity: Severity | str) -> list[Rule]:
    """Crea le regole dal YAML. La severità di una regola, se indicata, prevale su quella
    del detector; lo stesso vale per l'azione. I pattern si cercano senza distinguere
    maiuscole e minuscole."""
    return [
        Rule(
            id=config["id"],
            pattern=regex.compile(config["pattern"], regex.IGNORECASE),
            severity=Severity(config.get("severity", default_severity)),
            name=config.get("name"),
            action=Action(config["action"]) if "action" in config else None,
        )
        for config in configs
    ]


def most_severe(rules: list[Rule]) -> Rule:
    """La regola più grave; a parità di severità la prima nell'ordine del YAML."""
    return max(rules, key=lambda rule: rule.severity.rank)  # max tiene il primo a parità


def choose(rules: list[Rule], default_action: Action) -> tuple[Action, Rule]:
    """Sceglie l'azione e la regola del verdetto quando scattano più regole."""
    action = max((rule.action or default_action for rule in rules), key=lambda a: a.rank)
    return action, most_severe([r for r in rules if (r.action or default_action) is action])


_WHITESPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Porta il testo a una forma standard prima del confronto con le regole."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    return _WHITESPACE.sub(" ", text)

