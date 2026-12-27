"""Test latenza aggiunta dal gateway."""

import time

from fastapi.testclient import TestClient

from doganarail.api.app import create_app
from doganarail.api.timing import OVERHEAD_HEADER, TimedLLMClient
from doganarail.core.detector import Detector
from doganarail.core.engine import DecisionEngine
from doganarail.core.llm_client import LLMClient
from doganarail.core.models import RequestContext, Verdict
from doganarail.core.pipeline import PipelineOrchestrator

BODY = {"messages": [{"role": "user", "content": "ciao"}]}


class AllowDetector(Detector):
    def analyze(self, text: str, context: RequestContext) -> Verdict:
        return Verdict(detector="prova", action="allow")


class SlowLLMClient(LLMClient):
    """Modello che impiega 300 ms a rispondere."""

    def send(self, prompt: str) -> str:
        time.sleep(0.3)
        return "risposta"


def client_with(llm: LLMClient) -> TestClient:
    orchestrator = PipelineOrchestrator(
        inputDetectors=[AllowDetector()],
        outputDetectors=[AllowDetector()],
        engine=DecisionEngine(),
        llmClient=llm,
    )
    return TestClient(create_app(orchestrator))


def test_the_time_of_the_model_is_not_counted():
    started = time.perf_counter()
    response = client_with(TimedLLMClient(SlowLLMClient())).post("/v1/chat/completions", json=BODY)
    total_ms = (time.perf_counter() - started) * 1000
    overhead_ms = float(response.headers[OVERHEAD_HEADER])
    assert total_ms >= 300
    assert 0 <= overhead_ms < 100


def test_without_the_timed_client_the_whole_time_is_counted():
    response = client_with(SlowLLMClient()).post("/v1/chat/completions", json=BODY)
    assert float(response.headers[OVERHEAD_HEADER]) >= 300


def test_timed_client_returns_the_answer_of_the_wrapped_client():
    assert TimedLLMClient(SlowLLMClient()).send("ciao") == "risposta"


def test_every_response_has_the_header():
    response = client_with(SlowLLMClient()).get("/health")
    assert OVERHEAD_HEADER in response.headers
