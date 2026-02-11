import numpy as np
import librosa
import soundfile as sf
import io
import logging
from typing import Tuple, Optional
from app.config import settings

logger = logging.getLogger(__name__)


class AudioProcessor:
    """Service for audio processing and format conversion"""

    @staticmethod
    def load_audio_from_bytes(audio_bytes: bytes, format: str = "wav") -> Tuple[np.ndarray, int]:
        """
        Load audio from bytes

        Args:
            audio_bytes: Audio data as bytes
            format: Audio format (wav, opus, etc.)

        Returns:
            Tuple of (audio_array, sample_rate)
        """
        try:
            audio, sr = librosa.load(
                io.BytesIO(audio_bytes),
                sr=settings.SAMPLE_RATE,
                mono=True
            )

            logger.info(f"Loaded audio: {len(audio)} samples, {sr} Hz")
            return audio, sr

        except Exception as e:
            logger.error(f"Failed to load audio: {e}")
            raise ValueError(f"Invalid audio data: {e}")

    @staticmethod
    def validate_audio(audio: np.ndarray, max_duration: int = None) -> bool:
        """
        Validate audio data

        Args:
            audio: Audio array
            max_duration: Maximum duration in seconds

        Returns:
            True if valid
        """
        max_duration = max_duration or settings.MAX_DURATION_SECONDS

        # Check if audio is empty
        if len(audio) == 0:
            raise ValueError("Audio is empty")

        # Check duration
        duration = len(audio) / settings.SAMPLE_RATE
        if duration > max_duration:
            raise ValueError(f"Audio too long: {duration:.2f}s > {max_duration}s")

        # Check for NaN or Inf
        if np.any(np.isnan(audio)) or np.any(np.isinf(audio)):
            raise ValueError("Audio contains NaN or Inf values")

        # Check amplitude
        if np.max(np.abs(audio)) > 1.0:
            logger.warning(f"Audio amplitude > 1.0, normalizing")
            audio = audio / np.max(np.abs(audio))

        return True

    @staticmethod
    def normalize_audio(audio: np.ndarray, target_db: float = -20.0) -> np.ndarray:
        """
        Normalize audio to target dB level

        Args:
            audio: Input audio array
            target_db: Target level in dB

        Returns:
            Normalized audio array
        """
        # Calculate current level
        rms = np.sqrt(np.mean(audio ** 2))
        if rms == 0:
            return audio

        # Calculate gain
        current_db = 20 * np.log10(rms)
        gain = target_db - current_db

        # Apply gain
        audio_normalized = audio * (10 ** (gain / 20))

        # Clip to prevent distortion
        audio_normalized = np.clip(audio_normalized, -1.0, 1.0)

        return audio_normalized

    @staticmethod
    def apply_noise_reduction(audio: np.ndarray) -> np.ndarray:
        """
        Apply basic noise reduction

        Args:
            audio: Input audio array

        Returns:
            Filtered audio array
        """
        # Simple high-pass filter to remove low-frequency noise
        from scipy import signal

        # Design high-pass filter (cutoff at 80 Hz)
        sos = signal.butter(5, 80, 'hp', fs=settings.SAMPLE_RATE, output='sos')

        # Apply filter
        audio_filtered = signal.sosfilt(sos, audio)

        return audio_filtered

    @staticmethod
    def chunk_audio(
        audio: np.ndarray,
        chunk_duration_ms: int
    ) -> list[np.ndarray]:
        """
        Split audio into chunks

        Args:
            audio: Input audio array
            chunk_duration_ms: Chunk duration in milliseconds

        Returns:
            List of audio chunks
        """
        chunk_size = int(settings.SAMPLE_RATE * chunk_duration_ms / 1000)
        chunks = []

        for i in range(0, len(audio), chunk_size):
            chunk = audio[i:i + chunk_size]
            chunks.append(chunk)

        return chunks

    @staticmethod
    def calculate_duration_ms(audio: np.ndarray) -> int:
        """Calculate audio duration in milliseconds"""
        return int(len(audio) * 1000 / settings.SAMPLE_RATE)

    @staticmethod
    def convert_to_wav_bytes(audio: np.ndarray, sample_rate: int) -> bytes:
        """Convert audio array to WAV bytes"""
        with io.BytesIO() as buffer:
            sf.write(buffer, audio, sample_rate, format='WAV')
            return buffer.getvalue()


class AudioSecurity:
    """Security checks for audio input"""

    @staticmethod
    def check_file_size(audio_bytes: bytes, max_size_mb: int = None) -> bool:
        """Check if audio file size is within limits"""
        max_size = (max_size_mb or settings.MAX_REQUEST_SIZE_MB) * 1024 * 1024

        if len(audio_bytes) > max_size:
            raise ValueError(f"File too large: {len(audio_bytes)} > {max_size} bytes")

        return True

    @staticmethod
    def sanitize_audio(audio: np.ndarray) -> np.ndarray:
        """
        Sanitize audio to prevent malicious input

        Args:
            audio: Input audio

        Returns:
            Sanitized audio
        """
        # Remove any metadata by only keeping audio data
        audio_clean = audio.copy()

        # Ensure valid range
        audio_clean = np.clip(audio_clean, -1.0, 1.0)

        # Remove any DC offset
        audio_clean = audio_clean - np.mean(audio_clean)

        return audio_clean
