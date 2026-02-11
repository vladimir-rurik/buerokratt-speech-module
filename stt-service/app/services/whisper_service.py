import whisper
import torch
import numpy as np
import logging
from typing import Optional, Dict, Tuple
from app.config import settings
from app.models.schemas import TranscriptionSegment
import time

logger = logging.getLogger(__name__)


class WhisperService:
    """Service for managing Whisper model and transcription"""

    def __init__(self):
        self.model: Optional[whisper.Whisper] = None
        self.model_size = settings.MODEL_SIZE
        self.device = settings.DEVICE
        self._load_model()

    def _load_model(self):
        """Load Whisper model into memory"""
        try:
            logger.info(f"Loading Whisper model: {self.model_size}")
            start_time = time.time()

            self.model = whisper.load_model(
                self.model_size,
                device=self.device,
                download_root=settings.MODEL_PATH
            )

            load_time = time.time() - start_time
            logger.info(f"Model loaded in {load_time:.2f}s")
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            raise

    def reload_model(self, model_size: str):
        """Reload model with different size"""
        if model_size != self.model_size:
            logger.info(f"Reloading model with size: {model_size}")
            self.model_size = model_size
            self._load_model()

    async def transcribe(
        self,
        audio: np.ndarray,
        language: Optional[str] = None,
        word_timestamps: bool = False
    ) -> Tuple[str, float, list]:
        """
        Transcribe audio array to text

        Args:
            audio: Audio data as numpy array (float32, normalized to [-1, 1])
            language: Language code (e.g., 'et', 'en'). None for auto-detect.
            word_timestamps: Whether to return word-level timestamps

        Returns:
            Tuple of (text, confidence, segments)
        """
        start_time = time.time()

        try:
            # Prepare options
            options = {
                "fp16": torch.cuda.is_available(),
                "language": language if language else None,
                "word_timestamps": word_timestamps,
            }

            # Transcribe
            result = self.model.transcribe(audio, **options)

            # Calculate confidence (average segment prob)
            if result.get("segments"):
                confidence = np.mean([seg.get("no_speech_prob", 0) for seg in result["segments"]])
                confidence = 1 - confidence  # Convert to confidence score
            else:
                confidence = 0.0

            # Build segments list
            segments = []
            for seg in result.get("segments", []):
                segments.append(TranscriptionSegment(
                    start=seg["start"],
                    end=seg["end"],
                    text=seg["text"].strip(),
                    confidence=1 - seg.get("no_speech_prob", 0)
                ))

            transcription_time = time.time() - start_time
            logger.info(f"Transcription completed in {transcription_time:.2f}s")

            return result["text"].strip(), confidence, segments

        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            raise

    async def transcribe_stream(
        self,
        audio_chunks: list[np.ndarray],
        language: Optional[str] = None
    ) -> Tuple[str, float, list]:
        """
        Transcribe streaming audio chunks

        Args:
            audio_chunks: List of audio chunks
            language: Language code

        Returns:
            Tuple of (text, confidence, segments)
        """
        # Combine chunks
        combined_audio = np.concatenate(audio_chunks)

        # Use transcribe with language detection
        return await self.transcribe(combined_audio, language)

    def detect_language(self, audio: np.ndarray) -> Tuple[str, float]:
        """
        Detect language from audio

        Args:
            audio: Audio data as numpy array

        Returns:
            Tuple of (language_code, confidence)
        """
        try:
            # Trim audio to 30 seconds for language detection
            audio_trimmed = audio[:30 * settings.SAMPLE_RATE]

            # Detect language
            audio_tensor = torch.from_numpy(audio_trimmed).to(self.device)
            result = self.model.transcribe(audio_tensor, language=None)

            # Get detected language
            detected_lang = result.get("language", settings.DEFAULT_LANGUAGE)

            logger.info(f"Detected language: {detected_lang}")
            return detected_lang, 0.8  # Whisper doesn't provide confidence, using default

        except Exception as e:
            logger.error(f"Language detection failed: {e}")
            return settings.DEFAULT_LANGUAGE, 0.0


# Global singleton instance
_whisper_service: Optional[WhisperService] = None


def get_whisper_service() -> WhisperService:
    """Get or create Whisper service singleton"""
    global _whisper_service
    if _whisper_service is None:
        _whisper_service = WhisperService()
    return _whisper_service
