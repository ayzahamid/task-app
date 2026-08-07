from django.core.cache import cache

from shared.errors import TooManyAttempts

PREFIX = "throttle"


def used(key: str) -> int:
    return cache.get(f"{PREFIX}:{key}", 0)


def record(key: str, *, window: int) -> int:
    """Count one attempt against a key that forgets itself after the window."""
    full = f"{PREFIX}:{key}"
    # add() only writes when the key is absent, which is what sets the expiry
    # once per window rather than pushing it further out on every attempt.
    if cache.add(full, 1, timeout=window):
        return 1

    try:
        return cache.incr(full)
    except ValueError:
        # It expired between the add and the incr. Rare, and starting again is
        # the right answer.
        cache.add(full, 1, timeout=window)
        return 1


def check(key: str, *, limit: int, message: str) -> None:
    """Refuse if this key has already used up its allowance."""
    if used(key) >= limit:
        raise TooManyAttempts(message)


def forget(key: str) -> None:
    cache.delete(f"{PREFIX}:{key}")
