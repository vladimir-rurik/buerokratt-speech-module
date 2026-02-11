from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    """Application settings"""

    # Service
    SERVICE_NAME: str = "stt-service"
    VERSION: str = "1.0.0"
    DEBUG: bool = False

    # API
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    WORKERS: int = 4
    MAX_CONCURRENT_REQUESTS: int = 10

    # Whisper Model
    MODEL_SIZE: str = "medium"  # tiny, base, small, medium, large
    MODEL_PATH: str = "/models"
    DEVICE: str = "cpu"  # cpu or cuda

    # Audio Processing
    SAMPLE_RATE: int = 16000
    CHANNELS: int = 1
    CHUNK_DURATION_MS: int = 100  # For streaming
    MAX_DURATION_SECONDS: int = 30
    SUPPORTED_FORMATS: List[str] = ["audio/wav", "audio/opus", "audio/pcm"]

    # VAD (Voice Activity Detection)
    VAD_AGGRESSIVENESS: int = 2  # 0-3
    VAD_FRAME_DURATION_MS: int = 30

    # Languages
    DEFAULT_LANGUAGE: str = "et"
    SUPPORTED_LANGUAGES: List[str] = ["et", "en", "ru", "de", "fi", "lv", "lt"]
    AUTO_DETECT_LANGUAGE: bool = True

    # Cache
    REDIS_URL: str = "redis://redis:6379/0"
    CACHE_ENABLED: bool = True
    CACHE_TTL_SECONDS: int = 3600

    # Security
    ENABLE_ENCRYPTION: bool = True
    MAX_REQUEST_SIZE_MB: int = 10
    RATE_LIMIT_PER_MINUTE: int = 600

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"

    # Monitoring
    ENABLE_METRICS: bool = True
    METRICS_PORT: int = 9090

    # Data Retention
    AUDIO_RETENTION_SECONDS: int = 0  # Immediate deletion
    ENABLE_AUDIT_LOGGING: bool = True

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
