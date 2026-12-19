"""PipelineOrchestrator esegue in sequenza i detector di una fase e raccoglie i verdetti.
Conosce solo l'interfaccia Detector. I detector vengono eseguiti nell'ordine ricevuto,
che è quello del file YAML, e appena uno chiede il blocco i successivi non vengono eseguiti."""

from doganarail.core.detector import Detector
from doganarail.core.models import Action, RequestContext, Verdict


class PipelineOrchestrator:
    def __init__(self, detectors: list[Detector]) -> None:
        self.detectors: list[Detector] = []
        self.setDetectors(detectors)

    def setDetectors(self, detectors: list[Detector]) -> None:
        """Imposta i detector della pipeline, nell'ordine di esecuzione."""

        if not detectors:
            raise ValueError("la pipeline richiede almeno un detector")
        self.detectors = list(detectors)

    def run(self, text: str, context: RequestContext) -> list[Verdict]:
        """Esegue i detector in ordine e restituisce i verdetti raccolti.
        Se un detector restituisce block, i detector successivi non vengono eseguiti."""

        verdicts: list[Verdict] = []
        for detector in self.detectors:
            verdict = detector.analyze(text, context)
            verdicts.append(verdict)
            if verdict.action is Action.BLOCK:
                break
        return verdicts
