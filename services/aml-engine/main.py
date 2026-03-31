"""
Main entry point for the AML Engine service.
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from routers import score
from core.logging import configure_logging
from core.tracing import configure_tracing

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan handler for startup and shutdown events."""
    # Startup
    configure_logging()
    configure_tracing(app)
    yield
    # Shutdown
    pass

app = FastAPI(
    title="AML Engine",
    description="Minimal AML scoring service for Sprint 0",
    version="0.1.0",
    lifespan=lifespan
)

# Root-level health for convenience
@app.get("/health")
async def root_health():
    """Health check at root."""
    return {"status": "ok", "version": "0.1.0"}

# Include routers
app.include_router(score.router, prefix="/aml", tags=["scoring"])
