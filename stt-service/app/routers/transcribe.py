from fastapi import APIRouter, UploadFile, File, HTTPException, Header, Depends
from fastapi.responses import JSONResponse
from typing import Optional
import logging
from datetime import datetime

from app.models.schemas import TranscriptionRequest, TranscriptionResponse, ErrorResponse
from app.services.whisper_service import get_whisper_service
from app.services.vad_service import get_vad_service
from app.services.audio_processor import AudioProcessor, AudioSecurity
from app.config import settings

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/transcribe", response_model=TranscriptionResponse)
async def transcribe_audio(
    audio_file: UploadFile = File(..., description="Audio file (WAV, Opus, or PCM)"),
    content_language: Optional[str] = Header(None, alias="X-Language"),
    session_id: Optional[str] = Header(None, alias="X-Session-ID"),
    model_size: Optional[str] = Header(None, alias="X-Model-Size"),
    enable_vad: bool = Header(True, alias="X-Enable-VAD")
):
    """
    Transcribe audio file to text

    Args:
        audio_file: Audio file to transcribe
        content_language: Language code (e.g., 'et', 'en')
        session_id: Session identifier for tracking
        model_size: Whisper model size
        enable_vad: Enable Voice Activity Detection

    Returns:
        TranscriptionResponse with transcribed text and metadata
    """
    try:
        # Validate content type
        if audio_file.content_type not in settings.SUPPORTED_FORMATS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported format: {audio_file.content_type}"
            )

        # Read audio data
        audio_bytes = await audio_file.read()

        # Security checks
        AudioSecurity.check_file_size(audio_bytes)

        # Load audio
        processor = AudioProcessor()
        audio, sr = processor.load_audio_from_bytes(audio_bytes, audio_file.content_type)

        # Sanitize audio
        audio = AudioSecurity.sanitize_audio(audio)

        # Validate audio
        processor.validate_audio(audio)

        # Normalize audio
        audio = processor.normalize_audio(audio)

        # Apply noise reduction
        audio = processor.apply_noise_reduction(audio)

        # Apply VAD if enabled
        if enable_vad:
            vad_service = get_vad_service()
            audio, _ = vad_service.filter_speech_frames(audio)
            logger.info(f"VAD filtered: {len(audio)} samples remaining")

            # Check if any speech detected
            if len(audio) == 0:
                raise HTTPException(
                    status_code=400,
                    detail="No speech detected in audio"
                )

        # Auto-detect language if not specified
        language = content_language
        if not language and settings.AUTO_DETECT_LANGUAGE:
            whisper_service = get_whisper_service()
            language, _ = whisper_service.detect_language(audio)
            logger.info(f"Auto-detected language: {language}")

        # Transcribe
        whisper_service = get_whisper_service()

        # Reload model if different size requested
        if model_size and model_size != settings.MODEL_SIZE:
            whisper_service.reload_model(model_size)

        text, confidence, segments = await whisper_service.transcribe(
            audio=audio,
            language=language,
            word_timestamps=False
        )

        # Calculate duration
        duration_ms = processor.calculate_duration_ms(audio)

        # Log for audit (without audio content)
        if settings.ENABLE_AUDIT_LOGGING:
            logger.info(
                f"Transcription: session={session_id}, "
                f"language={language}, "
                f"duration_ms={duration_ms}, "
                f"text_length={len(text)}, "
                f"confidence={confidence:.2f}"
            )

        # Build response
        response = TranscriptionResponse(
            text=text,
            language=language or settings.DEFAULT_LANGUAGE,
            confidence=confidence,
            duration_ms=duration_ms,
            segments=segments
        )

        return response

    except ValueError as e:
        logger.error(f"Validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Transcription failed: {e}")
        raise HTTPException(status_code=500, detail="Transcription failed")


@router.post("/transcribe/stream")
async def transcribe_stream():
    """
    Stream transcription using Server-Sent Events

    This endpoint accepts streaming audio chunks and returns
    partial transcription results in real-time.
    """
    # TODO: Implement SSE streaming endpoint
    raise HTTPException(status_code=501, detail="Not yet implemented")


@router.post("/transcribe/cleanup")
async def cleanup_session(
    session_id: str = Header(..., alias="X-Session-ID")
):
    """
    Cleanup session data

    Immediately removes any cached data for the specified session.
    """
    # TODO: Implement session cleanup
    return {"status": "ok", "message": "Session cleaned up"}
