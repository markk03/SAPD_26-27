"""Test dell'Adapter verso il modello (HTTPLLMClient, MockLLMApi).
Il servizio MockServer non viene avviato: al suo posto c'è un trasporto HTTP finto di
httpx, che risponde come risponderebbe MockServer.
"""

import json

import httpx
import pytest

from doganarail.core.llm_client import LLMClient
from doganarail.infrastructure.llm_client import HTTPLLMClient, MockLLMApi

BASE_URL = "http://mock-llm:1080"


def chat_body(content: str) -> dict:
    """Risposta nel formato chat completions, come quella di MockServer."""
    return {
        "id": "chatcmpl-123",
        "object": "chat.completion",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }


def client_with(handler) -> HTTPLLMClient:
    """HTTPLLMClient con un MockLLMApi che usa il trasporto finto."""
    http = httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(handler))
    return HTTPLLMClient(BASE_URL, api=MockLLMApi(BASE_URL, client=http))


def test_http_client_is_an_llm_client():
    assert isinstance(HTTPLLMClient(BASE_URL), LLMClient)


def test_send_returns_only_the_text_of_the_response():
    client = client_with(lambda request: httpx.Response(200, json=chat_body("Roma.")))
    assert client.send("Capitale d'Italia?") == "Roma."


def test_request_uses_the_chat_completions_format():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=chat_body("ok"))

    client_with(handler).send("Ciao")

    request = seen[0]
    assert request.method == "POST"
    assert request.url.path == "/v1/chat/completions"
    payload = json.loads(request.content)
    assert payload["messages"] == [{"role": "user", "content": "Ciao"}]
    assert payload["model"] == "doganarail-mock-llm"


def test_timeout_becomes_timeout_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("troppo lento", request=request)

    with pytest.raises(TimeoutError):
        client_with(handler).send("Ciao")


def test_unreachable_model_raises_a_connection_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("rifiutata", request=request)

    with pytest.raises(httpx.ConnectError):
        client_with(handler).send("Ciao")


def test_http_error_status_is_an_error():
    with pytest.raises(httpx.HTTPStatusError):
        client_with(lambda request: httpx.Response(404)).send("Ciao")


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"choices": []},
        {"choices": [{"message": {}}]},
        {"choices": [{"message": {"content": 3}}]},
    ],
)
def test_unexpected_response_format_is_an_error(body):
    with pytest.raises(ValueError):
        client_with(lambda request: httpx.Response(200, json=body)).send("Ciao")
