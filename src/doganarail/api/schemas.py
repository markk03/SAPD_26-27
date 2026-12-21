"""Schemi di richiesta e risposta dell'interfaccia d'ingresso.
Il gateway usa lo stesso formato chat completions delle API dei modelli reali:
un client esistente cambia solo l'indirizzo a cui invia le richieste.
"""

import time

from pydantic import BaseModel, ConfigDict, Field

from doganarail.core.models import Action, Decision

GATEWAY_MODEL_NAME = "doganarail"

INPUT_REFUSAL = (
    "Richiesta rifiutata da DoganaRail: il messaggio non rispetta le regole di sicurezza. "
    "Codice richiesta: {request_id}."
)
OUTPUT_REFUSAL = (
    "La risposta del modello è stata bloccata da DoganaRail perché conteneva contenuti "
    "non sicuri. Codice richiesta: {request_id}."
)


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    role: str
    content: str


class ChatCompletionRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    model: str | None = None
    messages: list[ChatMessage] = Field(min_length=1)

    def last_user_message(self) -> str | None:
        """Testo dell'ultimo messaggio con role "user", o None se non c'è."""
        for message in reversed(self.messages):
            if message.role == "user":
                return message.content
        return None


def refusal_text(decision: Decision) -> str:
    """Testo del rifiuto: diverso se il blocco è avvenuto sulla domanda o sulla risposta.
    Non indica la regola scattata: rivelarla aiuterebbe un attaccante a riformulare il
    messaggio per aggirarla.
    """
    template = INPUT_REFUSAL if decision.event.phase == "input" else OUTPUT_REFUSAL
    return template.format(request_id=decision.event.request_id)


def chat_completion_response(decision: Decision, model: str | None) -> dict:
    """Risposta nel formato chat completions."""
    blocked = decision.action is Action.BLOCK
    event = decision.event
    return {
        "id": f"chatcmpl-{event.request_id}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model or GATEWAY_MODEL_NAME,
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": refusal_text(decision) if blocked else decision.text,
                },
                "finish_reason": "content_filter" if blocked else "stop",
            }
        ],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        "doganarail": {
            "request_id": event.request_id,
            "action": decision.action.value,
            "phase": event.phase,
        },
    }


def error_response(message: str, error_type: str, request_id: str | None = None) -> dict:
    """Corpo di errore nello stesso stile delle API reali."""
    body: dict = {"error": {"message": message, "type": error_type}}
    if request_id is not None:
        body["error"]["request_id"] = request_id
    return body
