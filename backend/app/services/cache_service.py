import redis
import json
import logging
from typing import Any, Optional
from app.core.config import settings

logger = logging.getLogger(__name__)

class RedisCacheService:
    _client: Optional[redis.Redis] = None
    _enabled: Optional[bool] = None

    @classmethod
    def get_client(cls) -> Optional[redis.Redis]:
        if cls._enabled is False:
            return None
        if cls._client is None:
            try:
                cls._client = redis.from_url(settings.REDIS_URL, decode_responses=True)
                cls._client.ping()
                cls._enabled = True
                logger.info("Successfully connected to Redis cache service.")
            except Exception as e:
                logger.warning(f"Could not connect to Redis for caching: {e}. Falling back to disabled/in-memory flow.")
                cls._enabled = False
                cls._client = None
        return cls._client

    @classmethod
    def get(cls, key: str) -> Optional[Any]:
        client = cls.get_client()
        if client:
            try:
                data = client.get(key)
                if data:
                    return json.loads(data)
            except Exception as e:
                logger.warning(f"Redis cache get failed for key '{key}': {e}")
        return None

    @classmethod
    def set(cls, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        client = cls.get_client()
        if client:
            try:
                serialized = json.dumps(value)
                if ttl:
                    client.setex(key, ttl, serialized)
                else:
                    client.set(key, serialized)
                return True
            except Exception as e:
                logger.warning(f"Redis cache set failed for key '{key}': {e}")
        return False

    @classmethod
    def delete(cls, key: str) -> bool:
        client = cls.get_client()
        if client:
            try:
                client.delete(key)
                return True
            except Exception as e:
                logger.warning(f"Redis cache delete failed for key '{key}': {e}")
        return False
