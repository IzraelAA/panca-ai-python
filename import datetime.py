"""Contoh simulasi penjadwal; jalankan dengan python3 "import datetime.py"."""

from datetime import datetime
import logging
from typing import Iterable, Mapping, Optional, cast

from task_scheduler.executor import TaskExecutor
from task_scheduler.models import Task
from task_scheduler.scheduler import Scheduler
from task_scheduler.strategies import StrategySelector
from task_scheduler.users import UserManager


DEFAULT_CONFIG: Mapping[str, object] = {
    "users": {"alice": 3, "bob": 5},
    "tasks": [
        {"user": "alice", "time": "12:00", "action": "sync", "target": "/data/x"},
        {"user": "bob", "time": "12:00", "action": "backup", "target": "/srv/y"},
        {"user": "alice", "time": "12:00", "action": "delete", "target": "/tmp/z"},
    ],
}


def run(
    config: Optional[Mapping[str, object]] = None,
    *,
    now: Optional[datetime] = None,
) -> None:
    """Jalankan simulasi baru; now dapat diberikan untuk memakai waktu tetap."""
    settings = DEFAULT_CONFIG if config is None else config
    quotas = cast(Mapping[str, int], settings["users"])
    task_configs = cast(Iterable[Mapping[str, object]], settings["tasks"])

    # Penghitung baru membuat kuota tiap simulasi terpisah tanpa mengubah konfigurasi.
    users = UserManager(quotas)
    # Validasi semua tugas sebelum eksekusi agar konfigurasi salah tidak berjalan sebagian.
    tasks = [Task.from_dict(data) for data in task_configs]

    # Strategi bawaan hanya menyimulasikan aksi (termasuk delete) melalui pesan log.
    scheduler = Scheduler(users, TaskExecutor(StrategySelector()))
    scheduler.run_due(tasks, now=now)


if __name__ == "__main__":
    # Pemanggil yang mengimpor skrip tetap bebas menentukan konfigurasi logging sendiri.
    logging.basicConfig(level=logging.INFO)
    run()
