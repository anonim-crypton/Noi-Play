from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable

logger = logging.getLogger(__name__)


class TimerManager:
    """Manages cancellable asyncio timers guarded by monotonic phase tokens."""

    def __init__(self) -> None:
        self._tasks: dict[int | str, asyncio.Task[None]] = {}
        self._tokens: dict[int | str, int] = {}
        self._counter: int = 0

    def next_token(self) -> int:
        """Generate a strictly increasing token."""
        self._counter += 1
        return self._counter

    def schedule(
        self,
        key: int | str,
        delay: float,
        phase: str,
        on_timeout: Callable[[str, int], Awaitable[None]],
    ) -> int:
        """
        Cancel any existing timer for `key` and schedule a new one.
        Returns the unique token assigned to this timer.
        """
        self.cancel(key)
        token = self.next_token()
        self._tokens[key] = token

        async def _runner() -> None:
            try:
                await asyncio.sleep(max(0.0, delay))
                if self._tokens.get(key) != token:
                    return
                await on_timeout(phase, token)
            except asyncio.CancelledError:
                return
            except Exception:
                logger.exception(
                    "Unhandled error in timer callback for key=%s phase=%s", key, phase
                )

        task = asyncio.create_task(_runner(), name=f"timer:{key}:{phase}:{token}")
        self._tasks[key] = task
        return token

    def is_valid(self, key: int | str, token: int) -> bool:
        """Return True if `token` is still the active timer token for `key`."""
        return self._tokens.get(key) == token

    def cancel(self, key: int | str) -> None:
        """Invalidate token and cancel running task for `key`."""
        self._tokens.pop(key, None)
        task = self._tasks.pop(key, None)
        if task is not None and not task.done():
            task.cancel()

    def cancel_all(self) -> None:
        """Cancel all active timers (used on bot shutdown)."""
        for key in list(self._tasks.keys()):
            self.cancel(key)
