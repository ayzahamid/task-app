from django.conf import settings
from django.core.cache import cache
from django.db import connection
from ninja import Router

router = Router()

# A dependency that was never asked for is not a dependency that is down.
NOT_CONFIGURED = "not configured"


def probe(check) -> str:
    try:
        check()
    except Exception as exc:
        return f"down: {type(exc).__name__}"
    return "up"


def touch_database() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")


def touch_redis() -> None:
    cache.set("health", "1", 5)
    cache.get("health")


@router.get("", url_name="health", auth=None)
def health(request):
    parts = {
        "database": probe(touch_database),
        # On a single instance the cache and the channel layer are in memory,
        # so there is nothing on the far end of a socket to ask.
        "redis": probe(touch_redis) if settings.REDIS_URL else NOT_CONFIGURED,
    }
    return {"ok": all(value in ("up", NOT_CONFIGURED) for value in parts.values()), **parts}
