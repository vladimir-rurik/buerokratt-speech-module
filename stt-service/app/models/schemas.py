from pydantic import BaseModel, Field, field_validator
from typing import Optional, List
from datetime import datetime
import uuid


class TranscriptionRequest(BaseModel):
    """Request model for transcription"""
    language: Optional[str] = Field(None, description="Language code (e.g., 'et', 'en')")
    model_size: Optional[str] = Field(None, description="Whisper model size")
    session_id: Optional[str] = Field(None, description="Session identifier")
    enable_vad: bool = Field(True, description="Enable Voice Activity Detection")
    word_timestamps: bool = Field(False, description="Return word-level timestamps")

    @field_validator('language')
    def validate_language(cls, v):
        from app.config import settings
        if v and v not in settings.SUPPORTED_LANGUAGES:
            raise ValueError(f"Unsupported language. Supported: {settings.SUPPORTED_LANGUAGES}")
        return v


class TranscriptionSegment(BaseModel):
    """A single segment of transcribed text"""
    start: float = Field(..., description="Start time in seconds")
    end: float = Field(..., description="End time in seconds")
    text: str = Field(..., description="Transcribed text")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score")


class TranscriptionResponse(BaseModel):
    """Response model for transcription"""
    text: str = Field(..., description="Full transcribed text")
    language: str = Field(..., description="Detected/specified language")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Overall confidence")
    duration_ms: int = Field(..., description="Audio duration in milliseconds")
    segments: List[TranscriptionSegment] = Field(default_factory=list, description="Transcription segments")

    class Config:
        json_schema_extra = {
            "example": {
                "text": "Tere, kuidas saan aidata?",
                "language": "et",
                "confidence": 0.95,
                "duration_ms": 2340,
                "segments": [
                    {
                        "start": 0.0,
                        "end": 1.5,
                        "text": "Tere,",
                        "confidence": 0.98
                    },
                    {
                        "start": 1.5,
                        "end": 2.34,
                        "text": "kuidas saan aidata?",
                        "confidence": 0.92
                    }
                ]
            }
        }


class StreamingTranscriptionChunk(BaseModel):
    """Chunk for streaming transcription"""
    text: str = Field(..., description="Partial transcribed text")
    is_final: bool = Field(False, description="Whether this is the final result")
    confidence: float = Field(..., ge=0.0, le=1.0)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ErrorResponse(BaseModel):
    """Error response model"""
    error: str = Field(..., description="Error message")
    code: str = Field(..., description="Error code")
    details: Optional[dict] = None


class HealthResponse(BaseModel):
    """Health check response"""
    status: str = Field(..., description="Service status")
    version: str = Field(..., description="Service version")
    model_loaded: bool = Field(..., description="Whether model is loaded")
    uptime_seconds: float = Field(..., description="Service uptime in seconds")


class MetricsResponse(BaseModel):
    """Metrics response"""
    total_requests: int = Field(..., description="Total requests processed")
    successful_requests: int = Field(..., description="Successful requests")
    failed_requests: int = Field(..., description="Failed requests")
    avg_latency_ms: float = Field(..., description="Average latency")
    active_sessions: int = Field(..., description="Active sessions")
