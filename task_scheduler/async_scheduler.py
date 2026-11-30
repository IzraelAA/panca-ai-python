"""Concurrent task scheduling with per-user quota reservations."""

import asyncio
from collections import defaultdict
from datetime import datetime
import logging
from typing import DefaultDict, Iterable, List, Optional

from .async_executor import AsyncTaskExecutor
from .models import Task
from .scheduler import is_due
from .users import UserManager


logger = logging.getLogger(__name__)


class AsyncScheduler:
    """Run due tasks concurrently without exceeding any user's quota.

    Each task reserves one quota unit before its handler is awaited. The
    reservation becomes usage on success and is released on failure or
    cancellation. A task that finds the remaining quota fully reserved waits
    for a running task of the same user to finish before deciding.
    """

    def __init__(self, users: UserManager, executor: AsyncTaskExecutor):
        self._users = users
        self._executor = executor
        self._reserved: DefaultDict[str, int] = defaultdict(int)
        self._waiters: DefaultDict[str, List["asyncio.Future[None]"]] = defaultdict(list)

    async def run_due(self, tasks: Iterable[Task], *, now: Optional[datetime] = None) -> None:
        """Run tasks due this minute concurrently and wait for all of them."""
        current = datetime.now() if now is None else now
        due = [task for task in tasks if is_due(task, current)]

        # Collect every outcome first so one cancelled task cannot leave
        # siblings running after this call returns.
        results = await asyncio.gather(
            *(self._run(task) for task in due), return_exceptions=True,
        )
        for result in results:
            if isinstance(result, BaseException):
                raise result

    async def _run(self, task: Task) -> None:
        if not await self._reserve(task):
            return
        succeeded = False
        try:
            succeeded = await self._executor.execute(task)
        finally:
            self._settle(task.user, succeeded)

    async def _reserve(self, task: Task) -> bool:
        user = task.user
        while True:
            # No await between the check and the increment, so the
            # reservation is atomic on the event loop.
            remaining = self._users.remaining(user)
            if remaining is None:
                logger.warning(
                    "Skipping task: user=%s action=%s; user is not registered",
                    user, task.action,
                )
                return False
            if remaining > self._reserved[user]:
                self._reserved[user] += 1
                return True
            if self._reserved[user] == 0:
                logger.warning(
                    "Skipping task: user=%s action=%s; quota exhausted",
                    user, task.action,
                )
                return False

            waiter = asyncio.get_running_loop().create_future()
            self._waiters[user].append(waiter)
            await waiter

    def _settle(self, user: str, succeeded: bool) -> None:
        # Synchronous so it completes even while the task is being cancelled.
        self._reserved[user] -= 1
        if succeeded:
            self._users.record_success(user)
        for waiter in self._waiters.pop(user, []):
            if not waiter.done():
                waiter.set_result(None)
