"""PipelineOrchestrator coordina l'elaborazione di ogni richiesta,
esegue in sequenza i detector di una fase conoscendo solo l'interfaccia Detector.
Dirige anche tutto il flusso della richiesta."""


from doganarail.core.detector import Detector
from doganarail.core.engine import DecisionEngine
from doganarail.core.failure import describe_error
from doganarail.core.llm_client import LLMClient
from doganarail.core.models import Action, Decision, RequestContext, Verdict

PHASES = ("input", "output")
LLM_DETECTOR_NAME = "llm"  # nome usato negli eventi per i guasti del modello


class LLMUnavailableError(Exception):
    """Il modello non è raggiungibile o non risponde in tempo."""


class PipelineOrchestrator:
    def __init__(
        self,
        inputDetectors: list[Detector],
        outputDetectors: list[Detector],
        engine: DecisionEngine,
        llmClient: LLMClient,
    ) -> None:
        self._inputDetectors: list[Detector] = []
        self._outputDetectors: list[Detector] = []
        self.setDetectors(inputDetectors, "input")
        self.setDetectors(outputDetectors, "output")
        self._engine = engine
        self._llmClient = llmClient

    def setDetectors(self, detectors: list[Detector], phase: str) -> None:
        """Imposta i detector di una fase, nell'ordine di esecuzione."""

        if phase not in PHASES:
            raise ValueError(f"fase non valida: {phase!r} (attese: input, output)")
        if not detectors:
            raise ValueError(f"la fase {phase} richiede almeno un detector")

        if phase == "input":
            self._inputDetectors = list(detectors)
        else:
            self._outputDetectors = list(detectors)

    def run(self, text: str, context: RequestContext) -> list[Verdict]:
        """Esegue i detector della fase indicata nel contesto e restituisce i verdetti."""

        detectors = self._inputDetectors if context.phase == "input" else self._outputDetectors
        verdicts: list[Verdict] = []
        for detector in detectors:
            verdict = detector.analyze(text, context)
            verdicts.append(verdict)
            if verdict.action is Action.BLOCK:
                break
        return verdicts

    def process(self, prompt: str, context: RequestContext) -> Decision:
        """Gestisce una richiesta dall'inizio alla fine.
        Controlla il messaggio in input: se è bloccato si ferma qui. Altrimenti lo
        manda al modello, controlla la risposta in output e restituisce la decisione.
        Se il modello non risponde, pubblica un evento di errore e solleva
        LLMUnavailableError."""

        if context.phase != "input":
            raise ValueError("process riceve il contesto di input")

        input_decision = self._engine.decide(self.run(prompt, context), prompt, context)
        if input_decision.action is Action.BLOCK:
            return input_decision

        output_context = context.model_copy(update={"phase": "output"})


        try:
            response = self._llmClient.send(input_decision.text)
        except Exception as error:
            reason = describe_error(error)
            failure = Verdict(detector=LLM_DETECTOR_NAME, action=Action.BLOCK, error=reason)
            self._engine.decide([failure], "", output_context)
            raise LLMUnavailableError(reason) from error

        return self._engine.decide(self.run(response, output_context), response, output_context)
