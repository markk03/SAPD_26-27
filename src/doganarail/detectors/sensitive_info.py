"""SensitiveInfoDetector: LLM02, fase di input (segnala) e di output (oscura).
Cerca dati sensibili con un formato noto (email, IBAN, codice fiscale,
carta di credito, telefono).
"""

from collections.abc import Callable

from doganarail.core.detector import Detector
from doganarail.core.models import Action, RequestContext, Verdict
from doganarail.detectors.common import Rule, choose

DETECTOR_NAME = "sensitive_info"


def iban_is_valid(value: str) -> bool:
    """Controlla che il codice di controllo dell'IBAN sia corretto."""
    iban = "".join(value.split()).upper()
    if len(iban) < 15 or not iban.isalnum():
        return False
    rearranged = iban[4:] + iban[:4]
    digits = "".join(str(int(ch, 36)) for ch in rearranged)
    return int(digits) % 97 == 1


def luhn_is_valid(value: str) -> bool:
    """Algoritmo di Luhn, usato dai numeri delle carte di pagamento."""
    digits = [int(ch) for ch in value if ch.isdigit()]
    if len(digits) < 13:
        return False
    total = 0
    for position, digit in enumerate(reversed(digits)):
        if position % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


VALIDATORS: dict[str, Callable[[str], bool]] = {
    "iban_it": iban_is_valid,
    "carta_di_credito": luhn_is_valid,
}


class SensitiveInfoDetector(Detector):
    def __init__(self, rules: list[Rule], action: Action | str) -> None:
        self._rules = list(rules)
        self._action = Action(action)

    def analyze(self, text: str, context: RequestContext) -> Verdict:
        matched: list[Rule] = []
        spans: list[tuple[int, int]] = []
        for rule in self._rules:
            is_valid = VALIDATORS.get(rule.name or "", lambda _: True)
            found = [m.span() for m in rule.pattern.finditer(text) if is_valid(m.group())]
            if found:
                matched.append(rule)
                spans.extend(found)

        if not matched:
            return Verdict(detector=DETECTOR_NAME, action=Action.ALLOW)
        action, chosen = choose(matched, self._action)
        return Verdict(
            detector=DETECTOR_NAME,
            action=action,
            rule=chosen.id,
            severity=chosen.severity,
            spans=sorted(spans),
        )
