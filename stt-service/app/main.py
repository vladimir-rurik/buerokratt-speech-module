from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.metrics import counter, histogram
import logging
import time
from prometheus_client import make_asgi_app
from contextlib import asynccontextmanager
from typing import Callable

from app.config import settings
from app.routers import transcribe
from app.models.schemas import HealthResponse, ErrorResponse

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Metrics
request_counter = counter(
    'stt_requests_total',
    'Total requests',
    ['endpoint', 'status']
)
request_duration = histogram(
    'stt_request_duration_seconds',
    'Request duration',
    ['endpoint']
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    logger.info(f"Starting {settings.SERVICE_NAME} v{settings.VERSION}")

    # Load model on startup
    from app.services.whisper_service import get_whisper_service
    try:
        whisper_service = get_whisper_service()
        logger.info("Whisper model loaded successfully")
    except Exception as e:
        logger.error(f"Failed to load Whisper model: {e}")
        raise

    yield

    logger.info("Shutting down service")


# Create FastAPI app
app = FastAPI(
    title=settings.SERVICE_NAME,
    version=settings.VERSION,
    description="Speech-to-Text service using OpenAI Whisper",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Middleware for request tracking
@app.middleware("http")
async def track_requests(request: Request, call_next: Callable) -> JSONResponse:
    """Middleware for tracking requests and metrics"""
    start_time = time.time()

    # Process request
    response = await call_next(request)

    # Calculate duration
    duration = time.time() - start_time

    # Update metrics
    endpoint = request.url.path
    status = response.status_code
    request_counter.labels(endpoint=endpoint, status=status).inc()
    request_duration.labels(endpoint=endpoint).observe(duration)

    # Log request
    logger.info(
        f"{request.method} {endpoint} - "
        f"Status: {status} - "
        f"Duration: {duration:.3f}s"
    )

    return response


# Include routers
app.include_router(transcribe.router, prefix="/voice", tags=["transcription"])


@app.get("/", tags=["health"])
async def root():
    """Root endpoint"""
    return {
        "service": settings.SERVICE_NAME,
        "version": settings.VERSION,
        "status": "running"
    }


@app.get("/health", response_model=HealthResponse, tags=["health"])
async def health_check():
    """
    Health check endpoint

    Returns service health status and model loading state.
    """
    from app.services.whisper_service import get_whisper_service

    whisper_service = get_whisper_service()

    return HealthResponse(
        status="healthy",
        version=settings.VERSION,
        model_loaded=whisper_service.model is not None,
        uptime_seconds=time.time()
    )


@app.get("/metrics", tags=["monitoring"])
async def metrics():
    """Prometheus metrics endpoint"""
    # Metrics are exposed via separate ASGI app
    pass


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)

    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="Internal server error",
            code="INTERNAL_ERROR",
            details={"detail": str(exc)} if settings.DEBUG else None
        ).model_dump()
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """HTTP exception handler"""
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=exc.detail,
            code="HTTP_ERROR"
        ).model_dump()
    )


# Mount Prometheus metrics app
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        workers=settings.WORKERS if not settings.DEBUG else 1,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower()
    )
