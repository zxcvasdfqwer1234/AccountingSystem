from django.core.cache.backends.base import BaseCache, DEFAULT_TIMEOUT
from django.core.cache.backends.redis import RedisCache
from django.core.cache.backends.locmem import LocMemCache

class FallbackCache(BaseCache):

    def __init__(self, location, params):
        super().__init__(params)

        self.redis = RedisCache(
            location,
            {
                "BACKEND": "django.core.cache.backends.redis.RedisCache",
                "LOCATION": location,
                "OPTIONS": params.get("OPTIONS", {}),
            }
        )

        self.memory = LocMemCache(
            "django-fallback-cache",
            {
                "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                "LOCATION": "django-fallback-cache",
            }
        )

    def get(self, key, default=None, version=None):
        try:
            return self.redis.get(key, default, version)
        except Exception:
            return self.memory.get(key, default, version)

    def set(self, key, value, timeout=DEFAULT_TIMEOUT, version=None):
        try:
            return self.redis.set(key, value, timeout, version)
        except Exception:
            return self.memory.set(key, value, timeout, version)

    def add(self, key, value, timeout=DEFAULT_TIMEOUT, version=None):
        try:
            return self.redis.add(key, value, timeout, version)
        except Exception:
            return self.memory.add(key, value, timeout, version)

    def incr(self, key, delta=1, version=None):
        try:
            return self.redis.incr(key, delta, version)
        except Exception:
            return self.memory.incr(key, delta, version)

    def delete(self, key, version=None):
        try:
            return self.redis.delete(key, version)
        except Exception:
            return self.memory.delete(key, version)

    def get_many(self, keys, version=None):
        try:
            return self.redis.get_many(keys, version)
        except Exception:
            return self.memory.get_many(keys, version)

    def set_many(self, data, timeout=DEFAULT_TIMEOUT, version=None):
        try:
            return self.redis.set_many(data, timeout, version)
        except Exception:
            return self.memory.set_many(data, timeout, version)

    def delete_many(self, keys, version=None):
        try:
            return self.redis.delete_many(keys, version)
        except Exception:
            return self.memory.delete_many(keys, version)

    def clear(self):
        try:
            return self.redis.clear()
        except Exception:
            return self.memory.clear()

    def has_key(self, key, version=None):
        try:
            return self.redis.has_key(key, version)
        except Exception:
            return self.memory.has_key(key, version)

    def touch(self, key, timeout=DEFAULT_TIMEOUT, version=None):
        try:
            return self.redis.touch(key, timeout, version)
        except Exception:
            return self.memory.touch(key, timeout, version)