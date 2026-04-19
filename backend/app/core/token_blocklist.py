"""Redis-backed refresh token blocklist.

When a refresh token is revoked (logout) or rotated (/refresh), its ``jti``
claim is written to Redis with a TTL matching the token's remaining lifetime.
The /refresh endpoint checks this blocklist before issuing a new token pair,
preventing use of stolen or previously-issued refresh tokens.
"""

from __future__ import annotations

import redis as _redis

from app.config.settings import settings

_BLOCKLIST_PREFIX = "rt_blocklist:"


def _get_client() -> _redis.Redis:  # type: ignore[type-arg]
    return _redis.from_url(settings.REDIS_URL, decode_responses=True)


def revoke_jti(jti: str, ttl_seconds: int) -> None:
    """Add *jti* to the blocklist for *ttl_seconds* seconds.

    After TTL expires Redis removes the key automatically — no cleanup needed.
    Silently no-ops if Redis is unavailable (fail-open to avoid breaking auth
    when cache is down, at the cost of not revoking that one token).
    """
    try:
        r = _get_client()
        r.setex(f"{_BLOCKLIST_PREFIX}{jti}", ttl_seconds, "1")
    except Exception:  # noqa: BLE001
        pass


def is_jti_revoked(jti: str) -> bool:
    """Return ``True`` if *jti* has been revoked.

    Fails closed on Redis errors — if we cannot check the blocklist we treat
    the token as revoked to be safe.
    """
    try:
        r = _get_client()
        return r.exists(f"{_BLOCKLIST_PREFIX}{jti}") == 1
    except Exception:  # noqa: BLE001
        return True
