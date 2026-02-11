import torch
import numpy as np
import logging
import io
import soundfile as sf
from typing import Tuple, Optional
from TTS.api import TTS
from TTS.utils.synthesizer import Synthesizer
from app.config import settings
import time

logger = logging.getLogger(__name__)


class TTSEngine:
    """Base class for TTS engines"""

    async def synthesize(
        self,
        text: str,
        voice: str,
        speed: float = 1.0,
        pitch: float = 1.0
    ) -> Tuple[np.ndarray, int]:
        """
        Synthesize speech from text

        Args:
            text: Text to synthesize
            voice: Voice identifier
            speed: Speed multiplier
            pitch: Pitch multiplier

        Returns:
            Tuple of (audio_array, sample_rate)
        """
        raise NotImplementedError


class CoquiTTSEngine(TTSEngine):
    """Coqui TTS engine"""

    def __init__(self):
        self.device = settings.DEVICE
        self.tts: Optional[TTS] = None
        self._load_models()

    def _load_models(self):
        """Load TTS models"""
        try:
            logger.info("Loading Coqui TTS models")

            # Load model for each voice
            self.voices = {}
            for voice_id in settings.SUPPORTED_VOICES:
                try:
                    # Model selection based on voice
                    model_name = self._get_model_for_voice(voice_id)

                    tts = TTS(
                        model_name=model_name,
                        progress_bar=False,
                        gpu=self.device == "cuda"
                    )

                    self.voices[voice_id] = tts
                    logger.info(f"Loaded voice: {voice_id}")

                except Exception as e:
                    logger.error(f"Failed to load voice {voice_id}: {e}")

            # Set default voice
            if settings.DEFAULT_VOICE in self.voices:
                self.tts = self.voices[settings.DEFAULT_VOICE]

            logger.info("Coqui TTS models loaded")

        except Exception as e:
            logger.error(f"Failed to load Coqui TTS: {e}")
            raise

    def _get_model_for_voice(self, voice_id: str) -> str:
        """Get Coqui model name for voice"""
        # Mapping of voice IDs to Coqui models
        model_map = {
            "estonian-male": "tts_models/et/common_voice/glow-tts",
            "estonian-female": "tts_models/et/common_voice/glow-tts",
            "english-male": "tts_models/en/ljspeech/glow-tts",
            "english-female": "tts_models/en/vctk/vits",
            "russian-male": "tts_models/ru/common_voice/glow-tts",
            "russian-female": "tts_models/ru/common_voice/vits",
        }

        return model_map.get(voice_id, model_map["english-male"])

    async def synthesize(
        self,
        text: str,
        voice: str,
        speed: float = 1.0,
        pitch: float = 1.0
    ) -> Tuple[np.ndarray, int]:
        """Synthesize speech using Coqui TTS"""
        try:
            # Get voice model
            tts_model = self.voices.get(voice, self.tts)

            if not tts_model:
                raise ValueError(f"Voice not found: {voice}")

            # Synthesize
            start_time = time.time()

            # Coqui TTS synthesis
            wav = tts_model.tts(
                text=text,
                speaker_idx=voice if voice in self.voices else None,
                speed=speed
            )

            synthesis_time = time.time() - start_time
            logger.info(f"Synthesis completed in {synthesis_time:.2f}s")

            # Apply pitch adjustment if needed
            if pitch != 1.0:
                wav = self._adjust_pitch(wav, pitch)

            audio = np.array(wav)
            sample_rate = settings.SAMPLE_RATE

            return audio, sample_rate

        except Exception as e:
            logger.error(f"Synthesis failed: {e}")
            raise

    def _adjust_pitch(self, audio: np.ndarray, pitch_factor: float) -> np.ndarray:
        """Adjust pitch of audio"""
        # Simple pitch shifting using resampling
        from scipy import signal

        # Calculate new sample rate for pitch shift
        new_sample_rate = int(settings.SAMPLE_RATE * pitch_factor)

        # Resample
        audio_shifted = signal.resample(audio, int(len(audio) * pitch_factor))

        return audio_shifted


class PiperTTSEngine(TTSEngine):
    """Piper TTS engine (fast, lightweight)"""

    def __init__(self):
        self.device = settings.DEVICE
        self.voices = {}
        self._load_models()

    def _load_models(self):
        """Load Piper models"""
        try:
            logger.info("Loading Piper TTS models")

            # Piper models are loaded on-demand
            # Model files should be in /voices directory
            logger.info("Piper TTS initialized")

        except Exception as e:
            logger.error(f"Failed to load Piper TTS: {e}")
            raise

    async def synthesize(
        self,
        text: str,
        voice: str,
        speed: float = 1.0,
        pitch: float = 1.0
    ) -> Tuple[np.ndarray, int]:
        """Synthesize speech using Piper"""
        try:
            # Import Piper
            from piper import PiperVoice

            # Load voice model
            model_path = f"{settings.VOICE_PATH}/{voice}.onnx"

            voice_model = PiperVoice.load(model_path)

            # Synthesize
            start_time = time.time()

            audio_array = voice_model.synthesize(
                text=text,
                speed=speed,
                noise_scale=0.667,
                noise_w=0.8
            )

            synthesis_time = time.time() - start_time
            logger.info(f"Piper synthesis completed in {synthesis_time:.2f}s")

            return audio_array, settings.SAMPLE_RATE

        except Exception as e:
            logger.error(f"Piper synthesis failed: {e}")
            raise


class TTSService:
    """Service for managing TTS engines"""

    def __init__(self):
        self.engine: Optional[TTSEngine] = None
        self._initialize_engine()

    def _initialize_engine(self):
        """Initialize TTS engine based on configuration"""
        if settings.TTS_ENGINE == "coqui":
            self.engine = CoquiTTSEngine()
        elif settings.TTS_ENGINE == "piper":
            self.engine = PiperTTSEngine()
        else:
            raise ValueError(f"Unsupported TTS engine: {settings.TTS_ENGINE}")

    async def synthesize(
        self,
        text: str,
        voice: Optional[str] = None,
        speed: Optional[float] = None,
        pitch: Optional[float] = None
    ) -> Tuple[np.ndarray, int]:
        """
        Synthesize speech from text

        Args:
            text: Text to synthesize
            voice: Voice identifier (default: settings.DEFAULT_VOICE)
            speed: Speed multiplier (default: settings.DEFAULT_SPEED)
            pitch: Pitch multiplier (default: settings.DEFAULT_PITCH)

        Returns:
            Tuple of (audio_array, sample_rate)
        """
        voice = voice or settings.DEFAULT_VOICE
        speed = speed or settings.DEFAULT_SPEED
        pitch = pitch or settings.DEFAULT_PITCH

        return await self.engine.synthesize(text, voice, speed, pitch)

    def get_available_voices(self) -> list:
        """Get list of available voices"""
        return settings.SUPPORTED_VOICES


# Global singleton instance
_tts_service: Optional[TTSService] = None


def get_tts_service() -> TTSService:
    """Get or create TTS service singleton"""
    global _tts_service
    if _tts_service is None:
        _tts_service = TTSService()
    return _tts_service
