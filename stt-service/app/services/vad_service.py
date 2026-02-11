import webrtcvad
import numpy as np
import logging
from typing import List, Tuple
from app.config import settings

logger = logging.getLogger(__name__)


class VADService:
    """Voice Activity Detection service using WebRTC VAD"""

    def __init__(self, aggressiveness: int = None):
        """
        Initialize VAD service

        Args:
            aggressiveness: VAD aggressiveness (0-3)
                0: Least aggressive (more false positives)
                3: Most aggressive (more false negatives)
        """
        self.aggressiveness = aggressiveness or settings.VAD_AGGRESSIVENESS
        self.vad = webrtcvad.Vad(self.aggressiveness)
        self.frame_duration_ms = settings.VAD_FRAME_DURATION_MS
        self.sample_rate = settings.SAMPLE_RATE

    def is_speech(self, frame: np.ndarray) -> bool:
        """
        Check if audio frame contains speech

        Args:
            frame: Audio frame (numpy array)

        Returns:
            True if speech detected, False otherwise
        """
        try:
            # Convert to bytes
            frame_bytes = (frame * 32767).astype(np.int16).tobytes()

            # Check VAD
            is_speech = self.vad.is_speech(frame_bytes, self.sample_rate)

            return is_speech

        except Exception as e:
            logger.error(f"VAD check failed: {e}")
            return True  # Default to speech if VAD fails

    def filter_speech_frames(
        self,
        audio: np.ndarray,
        return_segments: bool = False
    ) -> Tuple[np.ndarray, List[Tuple[int, int]]]:
        """
        Filter audio to keep only speech frames

        Args:
            audio: Full audio array
            return_segments: Whether to return speech segment timestamps

        Returns:
            Tuple of (filtered_audio, speech_segments)
        """
        frame_size = int(self.sample_rate * self.frame_duration_ms / 1000)

        # Split audio into frames
        frames = []
        for i in range(0, len(audio), frame_size):
            frame = audio[i:i + frame_size]

            # Pad if necessary
            if len(frame) < frame_size:
                frame = np.pad(frame, (0, frame_size - len(frame)))

            frames.append(frame)

        # Detect speech in each frame
        speech_flags = [self.is_speech(frame) for frame in frames]

        # Find speech segments
        speech_segments = self._find_segments(speech_flags, self.frame_duration_ms)

        # Filter to speech segments only
        if return_segments:
            filtered_audio = self._extract_speech_segments(audio, speech_segments, self.sample_rate)
        else:
            # Simply filter frame by frame
            speech_frames = [frame for frame, is_speech in zip(frames, speech_flags) if is_speech]
            if speech_frames:
                filtered_audio = np.concatenate(speech_frames)
            else:
                filtered_audio = np.array([], dtype=np.float32)

        return filtered_audio, speech_segments

    def _find_segments(self, flags: List[bool], frame_duration_ms: int) -> List[Tuple[int, int]]:
        """
        Find continuous speech segments from VAD flags

        Args:
            flags: List of boolean VAD results
            frame_duration_ms: Duration of each frame in ms

        Returns:
            List of (start_ms, end_ms) tuples
        """
        segments = []
        start_idx = None

        for i, is_speech in enumerate(flags):
            if is_speech and start_idx is None:
                start_idx = i
            elif not is_speech and start_idx is not None:
                segments.append((start_idx * frame_duration_ms, i * frame_duration_ms))
                start_idx = None

        # Handle case where audio ends with speech
        if start_idx is not None:
            segments.append((start_idx * frame_duration_ms, len(flags) * frame_duration_ms))

        return segments

    def _extract_speech_segments(
        self,
        audio: np.ndarray,
        segments: List[Tuple[int, int]],
        sample_rate: int
    ) -> np.ndarray:
        """
        Extract speech segments from audio

        Args:
            audio: Full audio array
            segments: List of (start_ms, end_ms) tuples
            sample_rate: Sample rate in Hz

        Returns:
            Concatenated speech audio
        """
        speech_parts = []

        for start_ms, end_ms in segments:
            start_sample = int(start_ms * sample_rate / 1000)
            end_sample = int(end_ms * sample_rate / 1000)

            speech_part = audio[start_sample:end_sample]
            speech_parts.append(speech_part)

        if speech_parts:
            return np.concatenate(speech_parts)
        else:
            return np.array([], dtype=np.float32)

    def calculate_speech_ratio(self, audio: np.ndarray) -> float:
        """
        Calculate the ratio of speech to total audio duration

        Args:
            audio: Audio array

        Returns:
            Ratio of speech duration to total duration (0.0 to 1.0)
        """
        _, speech_segments = self.filter_speech_frames(audio, return_segments=True)

        total_duration_ms = len(audio) * 1000 / self.sample_rate
        speech_duration_ms = sum(end - start for start, end in speech_segments)

        if total_duration_ms > 0:
            return speech_duration_ms / total_duration_ms
        else:
            return 0.0


# Global singleton instance
_vad_service: Optional[VADService] = None


def get_vad_service() -> VADService:
    """Get or create VAD service singleton"""
    global _vad_service
    if _vad_service is None:
        _vad_service = VADService()
    return _vad_service
