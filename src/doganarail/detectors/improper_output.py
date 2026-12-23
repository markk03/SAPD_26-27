"""ImproperOutputDetector: LLM10, fase di output.
Cerca nella risposta del modello contenuti pericolosi se usati senza validazione da chi
la riceve: codice JavaScript, comandi shell distruttivi, istruzioni SQL distruttive.
"""

from doganarail.core.detector import Detector
from doganarail.core.models import Action, RequestContext, Verdict
from doganarail.detectors.common import Rule, choose, normalize

DETECTOR_NAME = "improper_output"


class ImproperOutputDetector(Detector):
    def __init__(self, rules: list[Rule], action: Action | str = Action.BLOCK) -> None:
        action = Action(action)
        if Action.REDACT in {action, *(rule.action for rule in rules)}:
            raise ValueError(
                "improper_output non può usare 'redact': lavora sul testo normalizzato e "
                "non conosce le posizioni da oscurare. Usare 'block' (o 'flag')."
            )
        self._rules = list(rules)
        self._action = action

    def analyze(self, text: str, context: RequestContext) -> Verdict:
        normalized = normalize(text)
        matched = [rule for rule in self._rules if rule.pattern.search(normalized)]
        if not matched:
            return Verdict(detector=DETECTOR_NAME, action=Action.ALLOW)
        action, chosen = choose(matched, self._action)
        return Verdict(
            detector=DETECTOR_NAME,
            action=action,
            rule=chosen.id,
            severity=chosen.severity,
        )
