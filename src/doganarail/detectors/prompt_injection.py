"""PromptInjectionDetector: LLM01, fase di input.
Cerca nel messaggio le formule tipiche di prompt injection (ordini di ignorare le
istruzioni, richieste di rivelare il prompt di sistema, cambi di ruolo, finti
delimitatori di sistema).
"""

from doganarail.core.detector import Detector
from doganarail.core.models import Action, RequestContext, Verdict
from doganarail.detectors.common import Rule, choose, normalize

DETECTOR_NAME = "prompt_injection"


class PromptInjectionDetector(Detector):
    def __init__(self, rules: list[Rule], action: Action | str = Action.BLOCK) -> None:
        self._rules = list(rules)
        self._action = Action(action)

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
