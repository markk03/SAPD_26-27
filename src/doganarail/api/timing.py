"""Misura della latenza aggiunta dal gateway.
Per ogni richiesta il gateway restituisce la latenza che il gateway aggiunge,
misurata senza il rumore del modello simulato.
"""

import time
from contextvars import ContextVar

from fastapi import FastAPI, Request

from doganarail.core.llm_client import LLMClient

OVERHEAD_HEADER = "X-DoganaRail-Overhead-Ms"


_llm_seconds: ContextVar[list[float] | None] = ContextVar("llm_seconds", default=None)


class TimedLLMClient(LLMClient):
    """Client del modello che registra quanto tempo passa ad aspettare la risposta."""

    def __init__(self, wrapped: LLMClient) -> None:
        self._wrapped = wrapped

    def send(self, prompt: str) -> str:
        start = time.perf_counter()
        try:
            return self._wrapped.send(prompt)
        finally:
            times = _llm_seconds.get()
            if times is not None:
                times.append(time.perf_counter() - start)


def add_overhead_header(app: FastAPI) -> None:
    """Aggiunge a ogni risposta l'intestazione con la latenza aggiunta dal gateway."""

    @app.middleware("http")
    async def measure_overhead(request: Request, call_next):
        times: list[float] = []
        _llm_seconds.set(times)
        start = time.perf_counter()
        response = await call_next(request)
        overhead_ms = (time.perf_counter() - start - sum(times)) * 1000
        response.headers[OVERHEAD_HEADER] = f"{overhead_ms:.2f}"
        return response
