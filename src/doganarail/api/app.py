from fastapi import FastAPI

from doganarail import __version__


def create_app() -> FastAPI:
    app = FastAPI(title="DoganaRail gateway", version=__version__)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
