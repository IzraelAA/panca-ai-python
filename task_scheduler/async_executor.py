"""Asynchronous task execution through an awaitable handler or a logging-only simulation."""

import asyncio
import logging
from typing import Awaitable, Callable, Optional

from .models import Task


logger = logging.getLogger(__name__)


class AsyncTaskExecutor:
    def __init__(self, handler: Optional[Callable[[Task], Awaitable[None]]] = None):
        self._handler = handler

    async def execute(self, task: Task) -> bool:
        """Await the handler and return whether it completed successfully.

        Cancellation is logged and re-raised so callers can release resources.
        """
        logger.info(
            "Starting task: user=%s action=%s target=%s",
            task.user, task.action, task.target,
        )
        try:
            if self._handler is not None:
                await self._handler(task)
        except asyncio.CancelledError:
            logger.warning(
                "Task cancelled: user=%s action=%s target=%s",
                task.user, task.action, task.target,
            )
            raise
        except Exception:
            logger.exception(
                "Task failed: user=%s action=%s target=%s",
                task.user, task.action, task.target,
            )
            return False

        logger.info(
            "Task succeeded: user=%s action=%s target=%s",
            task.user, task.action, task.target,
        )
        return True
