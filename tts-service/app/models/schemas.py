from pydantic import BaseModel, Field, field_validator
from typing import Optional, List
from datetime import datetime


class SynthesisRequest(BaseModel):
    """Request model for text-to-speech synthesis"""
    text: str = Field(..., min_length=1, max_length=5000, description="Text to synthesize")
    speed: float = Field(1.0, ge=0.5, le=2.0, description="Speech speed multiplier")
    pitch: float = Field(1.0, ge=0.5, le=2.0, description="Pitch multiplier")
    output_format: str = Field("wav", description="Output audio format")
    language: Optional[str] = Field(None, description="Language code")

    @field_validator('text')
    def validate_text(cls, v):
        if not v or not v.strip():
            raise ValueError("Text cannot be empty")
        return v.strip()

    @field_validator('output_format')
    def validate_format(cls, v):
        from app.config import settings
        if v not in settings.OUTPUT_FORMATS:
            raise ValueError(f"Unsupported format. Supported: {settings.OUTPUT_FORMATS}")
        return v


class VoiceInfo(BaseModel):
    """Information about an available voice"""
    id: str = Field(..., description="Voice identifier")
    name: str = Field(..., description="Human-readable name")
    language: str = Field(..., description="Language code")
    gender: str = Field(..., description="Gender (male/female/neutral)")
    quality: str = Field(..., description="Quality level (low/medium/high)")
    sample_rate: int = Field(..., description="Sample rate in Hz")


class VoicesResponse(BaseModel):
    """Response model for voices list"""
    voices: List[VoiceInfo] = Field(default_factory=list, description="Available voices")


class SynthesisResponse(BaseModel):
    """Response model for synthesis"""
    audio: bytes = Field(..., description="Synthesized audio data")
    format: str = Field(..., description="Audio format")
    duration_ms: int = Field(..., description="Audio duration in milliseconds")
    voice: str = Field(..., description="Voice used")


class ErrorResponse(BaseModel):
    """Error response model"""
    error: str = Field(..., description="Error message")
    code: str = Field(..., description="Error code")
    details: Optional[dict] = None


class HealthResponse(BaseModel):
    """Health check response"""
    status: str = Field(..., description="Service status")
    version: str = Field(..., description="Service version")
    engine_loaded: bool = Field(..., description="Whether TTS engine is loaded")
    cache_enabled: bool = Field(..., description="Whether cache is enabled")
    uptime_seconds: float = Field(..., description="Service uptime in seconds")
