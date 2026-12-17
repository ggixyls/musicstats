"""A short-lived cache for read-only analytical results.

The key includes a version derived from the listening count. MusicStats only
inserts listening events; each committed insert changes the version. Old
entries expire automatically. Redis failure falls back to PostgreSQL.
"""
import json
import os

from prometheus_client import Counter
from redis import Redis
from redis.exceptions import RedisError

CACHE_EVENTS = Counter(
    "musicstats_cache_events_total",
    "Statistics cache outcomes",
    ["outcome"],
)

redis_url = os.getenv("REDIS_URL")
client = Redis.from_url(
    redis_url,
    decode_responses=True,
    socket_connect_timeout=0.25,
    socket_timeout=0.25,
) if redis_url else None


def read(key):
    if client is None:
        return None
    try:
        value = client.get(key)
        CACHE_EVENTS.labels("hit" if value is not None else "miss").inc()
        return json.loads(value) if value is not None else None
    except (RedisError, ValueError):
        CACHE_EVENTS.labels("error").inc()
        return None


def write(key, data):
    if client is None:
        return
    try:
        client.set(key, json.dumps(data), ex=60)
    except RedisError:
        CACHE_EVENTS.labels("error").inc()
