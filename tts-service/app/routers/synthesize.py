from fastapi import APIRouter, HTTPException, Header, Response
from fastapi.responses import StreamingResponse
from typing import Optional
import logging
import io
import soundfile as sf

from app.models.schemas import SynthesisRequest, SynthesisResponse, VoicesResponse, VoiceInfo
from app.services.tts_service import get_tts_service
from app.services.cache_service import get_cache_service
from app.config import settings

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/synthesize")
async def synthesize_speech(
    request: SynthesisRequest,
    content_language: Optional[str] = Header(None, alias="X-Language"),
    session_id: Optional[str] = Header(None, alias="X-Session-ID"),
    voice: Optional[str] = Header(None, alias="X-Voice")
):
    """
    Synthesize text to speech audio

    Args:
        request: Synthesis request with text, speed, pitch
        content_language: Language code
        session_id: Session identifier
        voice: Voice to use

    Returns:
        Audio data in specified format
    """
    try:
        # Determine voice
        selected_voice = voice or settings.DEFAULT_VOICE

        if selected_voice not in settings.SUPPORTED_VOICES:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported voice: {selected_voice}"
            )

        # Check cache first
        cache_service = get_cache_service()
        cached_result = await cache_service.get(
            request.text,
            selected_voice,
            request.speed,
            request.pitch
        )

        if cached_result:
            audio_bytes, sample_rate = cached_result
            duration_ms = int(len(audio_bytes) * 8 / (sample_rate * 2 * 16))  # Approximate

            logger.info(f"Returning cached audio for session={session_id}")

            return Response(
                content=audio_bytes,
                media_type="audio/wav",
                headers={
                    "X-Audio-Duration": str(duration_ms),
                    "X-Cache": "HIT"
                }
            )

        # Synthesize new audio
        tts_service = get_tts_service()
        audio, sample_rate = await tts_service.synthesize(
            text=request.text,
            voice=selected_voice,
            speed=request.speed,
            pitch=request.pitch
        )

        # Calculate duration
        duration_ms = int(len(audio) * 1000 / sample_rate)

        # Convert to WAV bytes
        with io.BytesIO() as buffer:
            sf.write(buffer, audio, sample_rate, format='WAV')
            audio_bytes = buffer.getvalue()

        # Cache result
        await cache_service.set(
            request.text,
            selected_voice,
            request.speed,
            request.pitch,
            audio,
            sample_rate
        )

        # Log for audit
        if settings.ENABLE_AUDIT_LOGGING:
            logger.info(
                f"Synthesis: session={session_id}, "
                f"voice={selected_voice}, "
                f"text_length={len(request.text)}, "
                f"duration_ms={duration_ms}"
            )

        return Response(
            content=audio_bytes,
            media_type="audio/wav",
            headers={
                "X-Audio-Duration": str(duration_ms),
                "X-Cache": "MISS"
            }
        )

    except ValueError as e:
        logger.error(f"Validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Synthesis failed: {e}")
        raise HTTPException(status_code=500, detail="Synthesis failed")


@router.get("/voices", response_model=VoicesResponse)
async def list_voices(
    language: Optional[str] = None
):
    """
    List available voices

    Args:
        language: Filter by language code (optional)

    Returns:
        List of available voices
    """
    voices = []

    for voice_id in settings.SUPPORTED_VOICES:
        # Parse voice ID
        parts = voice_id.split("-")
        if len(parts) >= 2:
            voice_lang = parts[0]
            voice_gender = parts[1]

            # Filter by language if specified
            if language and voice_lang != language:
                continue

            voices.append(VoiceInfo(
                id=voice_id,
                name=f"{voice_lang.capitalize()} {voice_gender.capitalize()}",
                language=voice_lang,
                gender=voice_gender,
                quality="high",
                sample_rate=settings.SAMPLE_RATE
            ))

    return VoicesResponse(voices=voices)


@router.delete("/cache")
async def clear_cache():
    """
    Clear TTS cache

    This endpoint clears all cached synthesis results.
    """
    cache_service = get_cache_service()
    deleted = await cache_service.clear()

    return {
        "status": "ok",
        "message": f"Cleared {deleted} cache entries"
    }
