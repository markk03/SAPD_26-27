"""Accesso al set di regole.
Questo modulo è l'unico punto del codice che sa leggere il formato YAML.
"""

from pathlib import Path
from typing import Any

import yaml

PHASES = ("input", "output")


class RuleSetError(ValueError):
    """Il set di regole non è leggibile o non ha la struttura attesa."""


def load_rule_set(rules_file: str | Path) -> dict[str, Any]:
    """Legge il file YAML e controlla la struttura minima."""
    path = Path(rules_file)
    try:
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except (OSError, yaml.YAMLError) as error:
        raise RuleSetError(f"Impossibile leggere il set di regole {path}: {error}") from error

    if not isinstance(data, dict):
        raise RuleSetError(f"{path}: il set di regole deve essere un dizionario YAML.")
    for phase in PHASES:
        if not isinstance(data.get(phase), list):
            raise RuleSetError(f"{path}: manca la lista '{phase}'.")

    policy = data.get("failure_policy", {})
    if policy.get("input", "block") != "block":
        raise RuleSetError(f"{path}: failure_policy.input deve essere 'block'")
    if policy.get("output", "block") not in {"block", "allow"}:
        raise RuleSetError(f"{path}: failure_policy.output deve essere 'block' o 'allow'.")

    return data
