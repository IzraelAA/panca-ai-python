"""Action strategies and selection of a strategy for each task."""

from abc import ABC, abstractmethod
import logging
from typing import Dict, Mapping, Optional

from .models import Task


logger = logging.getLogger(__name__)


class ActionStrategy(ABC):
    @abstractmethod
    def execute(self, task: Task) -> None:
        """Perform the action described by the task."""


class SyncStrategy(ActionStrategy):
    def execute(self, task: Task) -> None:
        logger.info("Simulating sync: user=%s target=%s", task.user, task.target)


class BackupStrategy(ActionStrategy):
    def execute(self, task: Task) -> None:
        logger.info("Simulating backup: user=%s target=%s", task.user, task.target)


class DeleteStrategy(ActionStrategy):
    def execute(self, task: Task) -> None:
        # The target is treated as data only; nothing on disk is touched.
        logger.info("Simulating delete: user=%s target=%s", task.user, task.target)


class GenericStrategy(ActionStrategy):
    def execute(self, task: Task) -> None:
        logger.info(
            "Simulating generic action: user=%s action=%s target=%s",
            task.user, task.action, task.target,
        )


def default_strategies() -> Dict[str, ActionStrategy]:
    return {"sync": SyncStrategy(), "backup": BackupStrategy(), "delete": DeleteStrategy()}


class StrategySelector:
    """Task handler that dispatches each task to the strategy for its action.

    Pass an instance to TaskExecutor as its handler. Actions without a
    registered strategy fall back to a generic simulation.
    """

    def __init__(self, strategies: Optional[Mapping[str, ActionStrategy]] = None):
        self._strategies = dict(default_strategies() if strategies is None else strategies)
        self._fallback = GenericStrategy()

    def register(self, action: str, strategy: ActionStrategy) -> None:
        """Add or replace the strategy used for an action name."""
        self._strategies[action] = strategy

    def __call__(self, task: Task) -> None:
        self._strategies.get(task.action, self._fallback).execute(task)
