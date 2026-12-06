import socket

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api import router
from app.config import Settings, get_settings
from app.db import Database
from app.security import AuthenticationError, IdentityProviderUnavailable, TokenVerifier

REPLICA = socket.gethostname()


def create_app(
    settings: Settings | None = None,
    database: Database | None = None,
    token_verifier: TokenVerifier | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="TicketRush API", version="1.0.0")
    app.state.database = database or Database.connect(settings.sqlalchemy_url())
    app.state.token_verifier = token_verifier or TokenVerifier(
        issuer=settings.oidc_issuer,
        audience=settings.oidc_audience,
        jwks_url=settings.oidc_jwks_url,
        jwks_cache_seconds=settings.jwks_cache_seconds,
    )
    app.include_router(router)

    @app.middleware("http")
    async def add_replica_header(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Replica"] = REPLICA
        return response

    @app.exception_handler(AuthenticationError)
    async def unauthorized(_: Request, error: AuthenticationError) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content={"detail": f"invalid or missing token: {error}"},
            headers={"WWW-Authenticate": 'Bearer error="invalid_token"'},
        )

    @app.exception_handler(IdentityProviderUnavailable)
    async def identity_provider_down(_: Request, error: IdentityProviderUnavailable) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": str(error)})

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, error: RequestValidationError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": jsonable_encoder(error.errors())})

    return app
