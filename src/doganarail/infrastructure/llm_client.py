"""Adapter verso il modello: HTTPLLMClient e MockLLMApi.
- MockLLMApi rappresenta il servizio esterno che simula il modello (MockServer).
  Come le API dei modelli reali, chatCompletion riceve una lista di  messaggi
  {"role", "content"} e restituisce un dizionario con la risposta e informazioni
  aggiuntive (id, token usati).
- HTTPLLMClient implementa l'interfaccia LLMClient del core. Riceve un semplice testo,
  lo traduce nel formato a messaggi (buildRequest), lo invia tramite
  chatCompletion e restituisce solo il testo della risposta (parseResponse).
"""

from typing import Any

import httpx

from doganarail.core.llm_client import LLMClient

DEFAULT_MODEL = "doganarail-mock-llm"
DEFAULT_TIMEOUT_S = 10.0
CHAT_COMPLETIONS_PATH = "/v1/chat/completions"


class MockLLMApi:
    """Il servizio che simula il modello, raggiunto via HTTP."""

    def __init__(
        self,
        baseURL: str,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        model: str = DEFAULT_MODEL,
        client: httpx.Client | None = None,
    ) -> None:
        self._model = model
        self._client = client or httpx.Client(base_url=baseURL, timeout=timeout_s)

    def chatCompletion(self, messages: list[dict]) -> dict:
        """Invia i messaggi al modello e restituisce la risposta completa."""
        try:
            response = self._client.post(
                CHAT_COMPLETIONS_PATH, json={"model": self._model, "messages": messages}
            )
        except httpx.TimeoutException as error:
            raise TimeoutError("il modello non ha risposto in tempo") from error
        response.raise_for_status()
        return response.json()


class HTTPLLMClient(LLMClient):
    """Implementa LLMClient traducendo verso il formato chat completions."""

    def __init__(self, baseURL: str, api: MockLLMApi | None = None) -> None:
        self._baseURL = baseURL
        self._api = api or MockLLMApi(baseURL)

    def send(self, prompt: str) -> str:
        request = self._buildRequest(prompt)
        body = self._api.chatCompletion(request["messages"])
        return self._parseResponse(body)

    def _buildRequest(self, prompt: str) -> dict:
        """Trasforma il testo nella lista di messaggi attesa dal modello."""
        return {"messages": [{"role": "user", "content": prompt}]}

    def _parseResponse(self, body: dict[str, Any]) -> str:
        """Estrae il solo testo della risposta generata."""
        try:
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise ValueError("risposta del modello in un formato inatteso") from error
        if not isinstance(content, str):
            raise ValueError("risposta del modello in un formato inatteso")
        return content
