"""DetectorRegistry è il registro dei detector. Mantiene l'associazione tra un
tipo (il campo type del YAML) e la sua factory. All'avvio la funzione build legge il file delle
regole e, per ogni voce attiva della fase richiesta, chiede alla factory di creare il
detector nell'ordine stabilito nel file."""

from pathlib import Path
from typing import Any

from doganarail.core.decorators import ErrorHandlingDecorator, TimeoutDecorator
from doganarail.core.detector import Detector
from doganarail.core.failure import AllowPolicy, BlockPolicy, FailurePolicy
from doganarail.detectors.factories import DetectorFactory
from doganarail.infrastructure.rule_set import PHASES, RuleSetError, load_rule_set

DEFAULT_TIMEOUT_MS = 50


class DetectorRegistry:
    def __init__(self) -> None:
        self._factories: dict[str, DetectorFactory] = {}
        self._loaded: dict[Path, dict[str, Any]] = {}

    def register(self, type: str, factory: DetectorFactory) -> None:
        """Associa un tipo del file YAML alla factory che crea quel detector."""
        self._factories[type] = factory

    def build(self, rules_file: str, phase: str) -> list[Detector]:
        """Crea i detector attivi di una fase, già avvolti nei decoratori."""
        if phase not in PHASES:
            raise ValueError(f"fase non valida: {phase!r} (attese: input, output)")
        rule_set = self._load(rules_file)
        timeout_ms = rule_set.get("timeout_ms", DEFAULT_TIMEOUT_MS)
        output_policy = rule_set.get("failure_policy", {}).get("output", "block")

        detectors: list[Detector] = []
        for entry in rule_set[phase]:
            if not entry.get("enabled", True):
                continue
            detector_type = entry.get("type")
            factory = self._factories.get(detector_type)
            if factory is None:
                raise RuleSetError(
                    f"tipo di detector sconosciuto: {detector_type!r}. "
                    f"Tipi registrati: {', '.join(sorted(self._factories))}"
                )
            policy = self._policy_for(phase, output_policy, detector_type)
            detectors.append(
                ErrorHandlingDecorator(TimeoutDecorator(factory.create(entry), timeout_ms), policy)
            )
        return detectors

    def _load(self, rules_file: str) -> dict[str, Any]:
        path = Path(rules_file).resolve()
        if path not in self._loaded:
            self._loaded[path] = load_rule_set(path)
        return self._loaded[path]

    @staticmethod
    def _policy_for(phase: str, output_policy: str, detector_type: str) -> FailurePolicy:
        if phase == "input" or output_policy == "block":
            return BlockPolicy(detector_type)
        return AllowPolicy(detector_type)
