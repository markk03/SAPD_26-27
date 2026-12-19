"""Test dell'interfaccia LLMClient."""

import pytest

from doganarail.core.llm_client import LLMClient


class EchoLLMClient(LLMClient):
    """Client finto: risponde ripetendo il prompt. Serve solo ai test."""

    def send(self, prompt: str) -> str:
        return f"eco: {prompt}"


def test_interface_cannot_be_instantiated():
    with pytest.raises(TypeError):
        LLMClient()


def test_subclass_without_send_cannot_be_instantiated():
    class IncompleteClient(LLMClient):
        pass

    with pytest.raises(TypeError):
        IncompleteClient()


def test_client_returns_plain_text():
    client: LLMClient = EchoLLMClient()
    assert client.send("ciao") == "eco: ciao"
