"""Task execution through a supplied handler or a logging-only simulation."""

import logging
from typing import Callable, Optional

from .models import Task


logger = logging.getLogger(__name__)


class TaskExecutor:
    def __init__(self, handler: Optional[Callable[[Task], None]] = None):
        self._handler = handler

    def execute(self, task: Task) -> bool:
        """Log execution and return whether the handler completed successfully."""
        logger.info(
            "Starting task: user=%s action=%s target=%s",
            task.user, task.action, task.target,
        )
        try:
            if self._handler is not None:
                self._handler(task)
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
