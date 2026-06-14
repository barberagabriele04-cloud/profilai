from contextlib import asynccontextmanager
from pathlib import Path

from anthropic import AuthenticationError, PermissionDeniedError, RateLimitError
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import config, interview, profile, sessions, users
from app.core.settings import settings
from app.utils.logging import configure_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    settings.storage_path.mkdir(parents=True, exist_ok=True)
    Path("./storage/data").mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="profilai",
    description=(
        "Backend per profilazione dell'apprendimento — colloquio strutturato in italiano "
        "+ generazione SKILL.md personale. Multi-modello Claude (Haiku/Sonnet/Opus) con "
        "prompt caching attivo."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AuthenticationError)
@app.exception_handler(PermissionDeniedError)
async def _anthropic_auth_handler(request: Request, exc: Exception) -> JSONResponse:
    # Non includere mai la key o il messaggio raw dell'SDK nella risposta/log.
    return JSONResponse(
        status_code=401,
        content={"detail": "API key Anthropic non valida o senza permessi. Controlla la key inserita."},
    )


@app.exception_handler(RateLimitError)
async def _anthropic_ratelimit_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={"detail": "Limite di rate Anthropic raggiunto. Riprova tra poco."},
    )


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(sessions.router)
app.include_router(interview.router)
app.include_router(profile.router)
app.include_router(users.router)
app.include_router(config.router)


_static_dir = Path(__file__).parent.parent / "static"
if _static_dir.is_dir():
    app.mount("/", StaticFiles(directory=_static_dir, html=True), name="static")
