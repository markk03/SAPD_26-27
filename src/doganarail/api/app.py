"""Interfaccia d'ingresso del gateway. Legge la richiesta,
crea il RequestContext, chiama PipelineOrchestrator.process
e trasforma la Decision in una risposta HTTP.
"""

import hashlib
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from doganarail import __version__
from doganarail.api.schemas import (
    ChatCompletionRequest,
    chat_completion_response,
    error_response,
)
from doganarail.api.timing import add_overhead_header
from doganarail.core.models import RequestContext
from doganarail.core.pipeline import LLMUnavailableError, PipelineOrchestrator


def client_id_from(request: Request) -> str:
    """Identificativo del client, usato da LLM06 per contare le richieste."""

    scheme, _, key = request.headers.get("authorization", "").partition(" ")
    key = key.strip()
    if scheme.lower() == "bearer" and key:
        return "key-" + hashlib.sha256(key.encode()).hexdigest()[:16]
    if request.client is not None:
        return f"ip-{request.client.host}"
    return "anonymous"


def create_app(orchestrator: PipelineOrchestrator | None = None) -> FastAPI:
    app = FastAPI(title="DoganaRail gateway", version=__version__)
    app.state.orchestrator = orchestrator
    add_overhead_header(app)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/v1/chat/completions", response_model=None)
    def chat_completions(body: ChatCompletionRequest, request: Request) -> dict | JSONResponse:
        orchestrator: PipelineOrchestrator | None = request.app.state.orchestrator
        if orchestrator is None:
            return JSONResponse(
                status_code=503,
                content=error_response("Gateway non ancora configurato.", "not_configured"),
            )

        prompt = body.last_user_message()
        if prompt is None:
            return JSONResponse(
                status_code=400,
                content=error_response(
                    "Serve almeno un messaggio con role 'user'.", "invalid_request_error"
                ),
            )

        context = RequestContext(
            request_id=uuid.uuid4().hex,
            client_id=client_id_from(request),
            phase="input",
        )
        try:
            decision = orchestrator.process(prompt, context)
        except LLMUnavailableError:
            return JSONResponse(
                status_code=502,
                content=error_response(
                    "Il modello non è al momento disponibile.",
                    "llm_unavailable",
                    request_id=context.request_id,
                ),
            )
        return chat_completion_response(decision, body.model)

    return app
