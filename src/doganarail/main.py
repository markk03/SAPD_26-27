"""Punto di composizione del gateway (avviato con: uvicorn doganarail.main:app).
È l'unico modulo che conosce le classi concrete di tutti i livelli. Qui si collegano:
- il DetectorRegistry con le quattro factory, che legge il file delle regole;
- l'adapter verso il modello (HTTPLLMClient) e quello verso Redis (RedisEventBus);
- il DecisionEngine con l'EventForwarder come osservatore;
- il PipelineOrchestrator, passato all'interfaccia d'ingresso.
"""

import logging
import os

from fastapi import FastAPI
from redis import Redis

from doganarail.api.app import create_app
from doganarail.api.timing import TimedLLMClient
from doganarail.core.engine import DecisionEngine
from doganarail.core.observer import EventForwarder
from doganarail.core.pipeline import PipelineOrchestrator
from doganarail.detectors.factories import (
    ImproperOutputDetectorFactory,
    PromptInjectionDetectorFactory,
    SensitiveInfoDetectorFactory,
    UnboundedConsumptionDetectorFactory,
)
from doganarail.detectors.registry import DetectorRegistry
from doganarail.infrastructure.event_bus import DEFAULT_CHANNEL, RedisEventBus
from doganarail.infrastructure.llm_client import DEFAULT_TIMEOUT_S, HTTPLLMClient, MockLLMApi

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def create_registry() -> DetectorRegistry:
    registry = DetectorRegistry()
    registry.register("prompt_injection", PromptInjectionDetectorFactory())
    registry.register("sensitive_info", SensitiveInfoDetectorFactory())
    registry.register("unbounded_consumption", UnboundedConsumptionDetectorFactory())
    registry.register("improper_output", ImproperOutputDetectorFactory())
    return registry


def create_gateway() -> FastAPI:
    rules_file = os.getenv("RULES_FILE", "config/rules.yaml")
    llm_base_url = os.getenv("LLM_BASE_URL", "http://localhost:1080")
    llm_timeout_s = float(os.getenv("LLM_TIMEOUT_S", DEFAULT_TIMEOUT_S))
    redis_url = os.getenv("REDIS_URL")

    registry = create_registry()
    engine = DecisionEngine()
    if redis_url:
        bus = RedisEventBus(Redis.from_url(redis_url), os.getenv("EVENTS_CHANNEL", DEFAULT_CHANNEL))
        engine.addObserver(EventForwarder(bus))

    orchestrator = PipelineOrchestrator(
        inputDetectors=registry.build(rules_file, "input"),
        outputDetectors=registry.build(rules_file, "output"),
        engine=engine,
        llmClient=TimedLLMClient(
            HTTPLLMClient(llm_base_url, api=MockLLMApi(llm_base_url, llm_timeout_s))
        ),
    )
    return create_app(orchestrator)


app = create_gateway()
