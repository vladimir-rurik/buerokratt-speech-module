from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    """Application settings for TTS service"""

    # Service
    SERVICE_NAME: str = "tts-service"
    VERSION: str = "1.0.0"
    DEBUG: bool = False

    # API
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8001
    WORKERS: int = 2
    MAX_CONCURRENT_REQUESTS: int = 20

    # TTS Engine
    TTS_ENGINE: str = "coqui"  # coqui or piper
    VOICE_PATH: str = "/voices"
    DEVICE: str = "cpu"  # cpu or cuda

    # Audio Processing
    SAMPLE_RATE: int = 22050
    OUTPUT_FORMATS: List[str] = ["wav", "opus", "mp3"]

    # Voice Settings
    DEFAULT_VOICE: str = "estonian-male"
    SUPPORTED_VOICES: List[str] = [
        "estonian-male",
        "estonian-female",
        "english-male",
        "english-female",
        "russian-male",
        "russian-female"
    ]

    # Cache
    REDIS_URL: str = "redis://redis:6379/1"
    CACHE_ENABLED: bool = True
    CACHE_TTL_SECONDS: int = 86400  # 24 hours

    # Text Processing
    MAX_TEXT_LENGTH: int = 5000
    DEFAULT_SPEED: float = 1.0
    DEFAULT_PITCH: float = 1.0
    SPEED_RANGE: tuple = (0.5, 2.0)
    PITCH_RANGE: tuple = (0.5, 2.0)

    # Security
    ENABLE_TEXT_SANITIZATION: bool = True
    MAX_REQUEST_SIZE_MB: int = 1
    RATE_LIMIT_PER_MINUTE: int = 100

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"

    # Monitoring
    ENABLE_METRICS: bool = True
    METRICS_PORT: int = 9091

    # Data Retention
    ENABLE_AUDIT_LOGGING: bool = True

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
