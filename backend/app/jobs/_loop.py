"""Persistent event loop for Celery workers.

asyncio.run() creates AND closes the event loop after each call. With asyncpg's
connection pool, this breaks subsequent tasks because the pool holds connections
tied to the now-closed loop.

Using a persistent loop (run_until_complete instead of asyncio.run) keeps the
same loop open across all task calls, so pooled connections remain valid.
"""

import asyncio

_loop: asyncio.AbstractEventLoop | None = None


def _get_loop() -> asyncio.AbstractEventLoop:
    global _loop
    if _loop is None or _loop.is_closed():
        _loop = asyncio.new_event_loop()
        asyncio.set_event_loop(_loop)
    return _loop


def run_async(coro):
    """Run an async coroutine from a synchronous Celery task using a persistent loop."""
    return _get_loop().run_until_complete(coro)
