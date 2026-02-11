import redis
import json
import hashlib
import logging
import io
import soundfile as sf
from typing import Optional, Tuple
import numpy as np
from app.config import settings

logger = logging.getLogger(__name__)


class CacheService:
    """Service for caching TTS results in Redis"""

    def __init__(self):
        self.redis_client: Optional[redis.Redis] = None
        self.enabled = settings.CACHE_ENABLED

        if self.enabled:
            try:
                self.redis_client = redis.from_url(
                    settings.REDIS_URL,
                    decode_responses=False  # Store binary data
                )
                self.redis_client.ping()
                logger.info("Redis cache initialized")
            except Exception as e:
                logger.warning(f"Failed to connect to Redis: {e}. Cache disabled.")
                self.enabled = False

    def _generate_cache_key(
        self,
        text: str,
        voice: str,
        speed: float,
        pitch: float
    ) -> str:
        """Generate cache key from synthesis parameters"""
        # Create hash of parameters
        params = f"{text}:{voice}:{speed}:{pitch}"
        hash_obj = hashlib.sha256(params.encode())
        return f"tts:{hash_obj.hexdigest()}"

    async def get(
        self,
        text: str,
        voice: str,
        speed: float,
        pitch: float
    ) -> Optional[Tuple[bytes, int]]:
        """
        Get cached audio data

        Args:
            text: Text that was synthesized
            voice: Voice identifier
            speed: Speed multiplier
            pitch: Pitch multiplier

        Returns:
            Tuple of (audio_bytes, sample_rate) if found, None otherwise
        """
        if not self.enabled:
            return None

        try:
            cache_key = self._generate_cache_key(text, voice, speed, pitch)

            # Get from Redis
            cached_data = self.redis_client.get(cache_key)

            if cached_data:
                # Deserialize
                data = json.loads(cached_data)
                audio_bytes = data["audio"].encode("latin1")
                sample_rate = data["sample_rate"]

                logger.info(f"Cache hit: {cache_key}")
                return audio_bytes, sample_rate
            else:
                logger.info(f"Cache miss: {cache_key}")
                return None

        except Exception as e:
            logger.error(f"Cache get failed: {e}")
            return None

    async def set(
        self,
        text: str,
        voice: str,
        speed: float,
        pitch: float,
        audio: np.ndarray,
        sample_rate: int
    ) -> bool:
        """
        Cache audio data

        Args:
            text: Text that was synthesized
            voice: Voice identifier
            speed: Speed multiplier
            pitch: Pitch multiplier
            audio: Audio array to cache
            sample_rate: Sample rate

        Returns:
            True if successful
        """
        if not self.enabled:
            return False

        try:
            cache_key = self._generate_cache_key(text, voice, speed, pitch)

            # Convert audio to bytes
            with io.BytesIO() as buffer:
                sf.write(buffer, audio, sample_rate, format='WAV')
                audio_bytes = buffer.getvalue()

            # Serialize
            data = {
                "audio": audio_bytes.decode("latin1"),
                "sample_rate": sample_rate
            }

            # Store in Redis with TTL
            self.redis_client.setex(
                cache_key,
                settings.CACHE_TTL_SECONDS,
                json.dumps(data)
            )

            logger.info(f"Cached: {cache_key}")
            return True

        except Exception as e:
            logger.error(f"Cache set failed: {e}")
            return False

    async def clear(self, pattern: str = "tts:*") -> int:
        """
        Clear cache entries matching pattern

        Args:
            pattern: Redis key pattern

        Returns:
            Number of keys deleted
        """
        if not self.enabled:
            return 0

        try:
            keys = self.redis_client.keys(pattern)
            if keys:
                return self.redis_client.delete(*keys)
            return 0

        except Exception as e:
            logger.error(f"Cache clear failed: {e}")
            return 0

    async def get_stats(self) -> dict:
        """Get cache statistics"""
        if not self.enabled:
            return {"enabled": False}

        try:
            info = self.redis_client.info("stats")
            keys = self.redis_client.keys("tts:*")

            return {
                "enabled": True,
                "total_keys": len(keys),
                "hits": info.get("keyspace_hits", 0),
                "misses": info.get("keyspace_misses", 0)
            }

        except Exception as e:
            logger.error(f"Cache stats failed: {e}")
            return {"enabled": True, "error": str(e)}


# Global singleton instance
_cache_service: Optional[CacheService] = None


def get_cache_service() -> CacheService:
    """Get or create cache service singleton"""
    global _cache_service
    if _cache_service is None:
        _cache_service = CacheService()
    return _cache_service
