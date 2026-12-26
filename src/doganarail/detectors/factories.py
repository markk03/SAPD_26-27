"""DetectorFactory e le quattro factory concrete. Ogni factory riceve la configurazione di un singolo controllo,
letta dal file YAML, e costruisce il proprio detector con regole, soglie e azioni indicate.
"""

from abc import ABC, abstractmethod

from doganarail.core.detector import Detector
from doganarail.core.models import Action, Severity
from doganarail.detectors.common import compile_rules
from doganarail.detectors.improper_output import ImproperOutputDetector
from doganarail.detectors.prompt_injection import PromptInjectionDetector
from doganarail.detectors.sensitive_info import SensitiveInfoDetector
from doganarail.detectors.unbounded_consumption import UnboundedConsumptionDetector


class DetectorFactory(ABC):
    """Classe astratta delle factory."""

    @abstractmethod
    def create(self, config: dict) -> Detector:
        """Crea il detector a partire dalla sua voce del file YAML."""


class PromptInjectionDetectorFactory(DetectorFactory):
    def create(self, config: dict) -> Detector:
        return PromptInjectionDetector(
            compile_rules(config["rules"], config.get("severity", Severity.HIGH)),
            action=config.get("action", Action.BLOCK),
        )


class SensitiveInfoDetectorFactory(DetectorFactory):
    def create(self, config: dict) -> Detector:
        return SensitiveInfoDetector(
            compile_rules(config["rules"], config.get("severity", Severity.MEDIUM)),
            action=config["action"],
        )


class UnboundedConsumptionDetectorFactory(DetectorFactory):
    def create(self, config: dict) -> Detector:
        default_severity = config.get("severity", Severity.MEDIUM)
        rules = {rule["name"]: rule for rule in config.get("rules", [])}
        length = rules.get("lunghezza", {"id": "UC-001", "severity": Severity.MEDIUM})
        rate = rules.get("frequenza", {"id": "UC-002", "severity": Severity.HIGH})
        return UnboundedConsumptionDetector(
            max_chars=config["max_chars"],
            max_requests_per_minute=config["max_requests_per_minute"],
            action=config.get("action", Action.BLOCK),
            length_rule=(length["id"], length.get("severity", default_severity)),
            rate_rule=(rate["id"], rate.get("severity", default_severity)),
        )


class ImproperOutputDetectorFactory(DetectorFactory):
    def create(self, config: dict) -> Detector:
        return ImproperOutputDetector(
            compile_rules(config["rules"], config.get("severity", Severity.HIGH)),
            action=config.get("action", Action.BLOCK),
        )
