"""Penjadwalan tugas secara berurutan berdasarkan menit dan sisa kuota."""

from datetime import datetime
import logging
from typing import Iterable, Optional

from .executor import TaskExecutor
from .models import Task
from .users import UserManager


logger = logging.getLogger(__name__)


def is_due(task: Task, current: datetime) -> bool:
    """Periksa apakah jam dan menit tugas sama dengan waktu acuan."""
    # Jadwal hanya memiliki presisi menit; detik tidak ikut dibandingkan.
    return (task.scheduled_time.hour, task.scheduled_time.minute) == (
        current.hour, current.minute,
    )


class Scheduler:
    def __init__(self, users: UserManager, executor: TaskExecutor):
        self._users = users
        self._executor = executor

    def run_due(self, tasks: Iterable[Task], *, now: Optional[datetime] = None) -> None:
        """Jalankan tugas yang cocok dengan menit ini menggunakan sisa kuota."""
        # Ambil satu acuan waktu agar pergantian menit tidak memengaruhi satu batch.
        current = datetime.now() if now is None else now

        for task in tasks:
            if not is_due(task, current):
                continue

            remaining = self._users.remaining(task.user)
            if remaining is None:
                logger.warning(
                    "Skipping task: user=%s action=%s; user is not registered",
                    task.user, task.action,
                )
                continue
            if remaining == 0:
                logger.warning(
                    "Skipping task: user=%s action=%s; quota exhausted",
                    task.user, task.action,
                )
                continue

            # Kegagalan tidak memakai kuota, sehingga tugas berikutnya tetap berpeluang jalan.
            if self._executor.execute(task):
                self._users.record_success(task.user)
