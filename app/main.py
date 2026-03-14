from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import settings

# ---------------------------------------------------------------------------
# Lifespan – startup / shutdown hooks
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler.

    Code before ``yield`` runs at startup; code after ``yield`` runs at
    shutdown.  Add database pool warm-up, cache priming, background task
    setup, etc. here.
    """
    # ---- Startup ----
    print(f"🚀  Starting {settings.APP_NAME} v{settings.APP_VERSION}")

    # Uncomment to auto-create tables in development (prefer Alembic in prod):
    # from app.core.database import create_all_tables
    # await create_all_tables()

    yield

    # ---- Shutdown ----
    print(f"🛑  Shutting down {settings.APP_NAME}")

    # Dispose the async engine connection pool gracefully.
    from app.core.database import engine

    await engine.dispose()


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance.

    Separating construction from the module-level ``app`` object makes it
    easy to create isolated instances in tests.
    """
    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        debug=settings.APP_DEBUG,
        lifespan=lifespan,
        # Swagger UI at /docs, ReDoc at /redoc
        docs_url="/docs" if settings.APP_DEBUG else None,
        redoc_url="/redoc" if settings.APP_DEBUG else None,
        openapi_url="/openapi.json" if settings.APP_DEBUG else None,
        description=(
            "## FastAPI Skeleton\n\n"
            "A production-ready FastAPI application skeleton with:\n"
            "- **JWT authentication** (OAuth2 password flow)\n"
            "- **Async SQLAlchemy** with PostgreSQL\n"
            "- **Pydantic v2** schemas\n"
            "- **CORS**, **GZip** middleware\n"
            "- Versioned API (`/api/v1`)\n"
        ),
        contact={
            "name": "API Support",
            "email": "support@example.com",
        },
        license_info={
            "name": "MIT",
            "url": "https://opensource.org/licenses/MIT",
        },
    )

    # -----------------------------------------------------------------------
    # Middleware  (applied in reverse order – last registered runs first)
    # -----------------------------------------------------------------------

    # GZip compress responses larger than 1 KB
    application.add_middleware(GZipMiddleware, minimum_size=1024)

    # CORS
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[str(origin) for origin in settings.ALLOWED_ORIGINS] or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # -----------------------------------------------------------------------
    # Exception handlers
    # -----------------------------------------------------------------------

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """Return a readable 422 response for Pydantic validation errors."""
        errors = []
        for error in exc.errors():
            errors.append(
                {
                    "field": " -> ".join(str(loc) for loc in error["loc"]),
                    "message": error["msg"],
                    "type": error["type"],
                }
            )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": "Validation error", "errors": errors},
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        """Catch-all handler that prevents stack traces leaking to clients."""
        if settings.APP_DEBUG:
            raise exc  # let FastAPI's default debugger handle it
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An unexpected error occurred. Please try again later."},
        )

    # -----------------------------------------------------------------------
    # Routers
    # -----------------------------------------------------------------------

    application.include_router(api_router, prefix="/api")

    # -----------------------------------------------------------------------
    # Health-check endpoint (outside versioned prefix for load-balancer probes)
    # -----------------------------------------------------------------------

    @application.get(
        "/health",
        tags=["health"],
        summary="Health check",
        description="Returns `200 OK` with basic service information. Used by load balancers and monitoring tools.",
        response_model=dict,
    )
    async def health_check() -> dict:
        return {
            "status": "ok",
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
        }

    return application


# ---------------------------------------------------------------------------
# Module-level app instance  (used by Uvicorn: uvicorn app.main:app)
# ---------------------------------------------------------------------------

app = create_app()
