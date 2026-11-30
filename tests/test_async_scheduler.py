import asyncio
from datetime import datetime
import logging
import unittest

from task_scheduler.async_executor import AsyncTaskExecutor
from task_scheduler.async_scheduler import AsyncScheduler
from task_scheduler.models import Task
from task_scheduler.users import UserManager


NOW = datetime(2026, 11, 30, 12, 0, 30)


def make_task(user, action, time="12:00"):
    return Task.from_dict({"user": user, "time": time, "action": action, "target": f"/{action}"})


async def run_due(scheduler, tasks):
    # Batas waktu mengubah cadangan kuota yang bocor menjadi kegagalan, bukan tes yang macet.
    await asyncio.wait_for(scheduler.run_due(tasks, now=NOW), timeout=1)


class AsyncSchedulerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.sync = make_task("alice", "sync")
        self.delete = make_task("alice", "delete")
        self.backup = make_task("bob", "backup")

    async def test_only_tasks_due_this_minute_run(self):
        users = UserManager({"alice": 3})
        received = []

        async def handler(task):
            received.append(task)

        later = make_task("alice", "later", time="12:01")
        scheduler = AsyncScheduler(users, AsyncTaskExecutor(handler))

        with self.assertLogs("task_scheduler.async_executor", level="INFO"):
            await run_due(scheduler, [later, self.sync])

        self.assertEqual(received, [self.sync])
        self.assertEqual(users.remaining("alice"), 2)

    async def test_tasks_run_concurrently_when_quota_allows(self):
        users = UserManager({"alice": 2})
        started = []
        both_started = asyncio.Event()

        async def handler(task):
            started.append(task.action)
            if len(started) == 2:
                both_started.set()
            # Jika tugas berjalan berurutan, tugas pertama akan habis waktu di sini.
            await asyncio.wait_for(both_started.wait(), timeout=1)

        scheduler = AsyncScheduler(users, AsyncTaskExecutor(handler))
        with self.assertLogs("task_scheduler.async_executor", level="INFO") as logs:
            await run_due(scheduler, [self.sync, self.delete])

        self.assertEqual(started, ["sync", "delete"])
        self.assertEqual(users.remaining("alice"), 0)
        self.assertNotIn(logging.ERROR, [record.levelno for record in logs.records])

    async def test_quota_of_one_allows_at_most_one_running_task_per_user(self):
        users = UserManager({"alice": 1})
        calls = []
        active = 0
        max_active = 0

        async def handler(task):
            nonlocal active, max_active
            active += 1
            max_active = max(max_active, active)
            calls.append(task.action)
            await asyncio.sleep(0.01)
            active -= 1

        scheduler = AsyncScheduler(users, AsyncTaskExecutor(handler))
        with self.assertLogs("task_scheduler.async_scheduler", level="WARNING") as logs:
            await run_due(scheduler, [self.sync, self.delete])

        self.assertEqual(calls, ["sync"])
        self.assertEqual(max_active, 1)
        self.assertEqual(users.remaining("alice"), 0)
        self.assertEqual(len(logs.records), 1)
        for value in ("alice", "delete", "quota"):
            self.assertIn(value, logs.records[0].getMessage())

    async def test_waiting_task_does_not_block_other_users(self):
        users = UserManager({"alice": 1, "bob": 1})
        bob_finished = asyncio.Event()
        events = []

        async def handler(task):
            events.append(task.action)
            if task.action == "backup":
                bob_finished.set()
            else:
                # Tugas Alice baru selesai setelah tugas Bob berjalan.
                await asyncio.wait_for(bob_finished.wait(), timeout=1)

        scheduler = AsyncScheduler(users, AsyncTaskExecutor(handler))
        with self.assertLogs("task_scheduler.async_scheduler", level="WARNING"):
            await run_due(scheduler, [self.sync, self.delete, self.backup])

        self.assertEqual(events, ["sync", "backup"])
        self.assertEqual(users.remaining("alice"), 0)
        self.assertEqual(users.remaining("bob"), 0)

    async def test_failure_releases_quota_for_waiting_task(self):
        users = UserManager({"alice": 1})
        events = []

        async def handler(task):
            events.append(("start", task.action))
            await asyncio.sleep(0.01)
            events.append(("end", task.action))
            if task.action == "sync":
                raise RuntimeError("sync failed")

        scheduler = AsyncScheduler(users, AsyncTaskExecutor(handler))
        with self.assertLogs("task_scheduler.async_executor", level="ERROR"):
            await run_due(scheduler, [self.sync, self.delete])

        self.assertEqual(events, [
            ("start", "sync"), ("end", "sync"),
            ("start", "delete"), ("end", "delete"),
        ])
        self.assertEqual(users.remaining("alice"), 0)

    async def test_cancelled_task_releases_quota_for_waiting_task(self):
        users = UserManager({"alice": 1})
        completed = []

        async def handler(task):
            await asyncio.sleep(0)
            if task.action == "sync":
                raise asyncio.CancelledError
            # Jika run_due kembali sebelum semua tugas selesai, tugas ini belum tercatat.
            await asyncio.sleep(0.01)
            completed.append(task.action)

        scheduler = AsyncScheduler(users, AsyncTaskExecutor(handler))
        with self.assertLogs("task_scheduler.async_executor", level="INFO"):
            with self.assertRaises(asyncio.CancelledError):
                await run_due(scheduler, [self.sync, self.delete])

        self.assertEqual(completed, ["delete"])
        self.assertEqual(users.remaining("alice"), 0)

    async def test_cancelling_run_releases_reservations(self):
        users = UserManager({"alice": 1})
        block = True
        started = asyncio.Event()
        completed = []

        async def handler(task):
            started.set()
            if block:
                await asyncio.Event().wait()
            completed.append(task.action)

        scheduler = AsyncScheduler(users, AsyncTaskExecutor(handler))
        with self.assertLogs("task_scheduler.async_executor", level="INFO"):
            run = asyncio.ensure_future(scheduler.run_due([self.sync, self.delete], now=NOW))
            await asyncio.wait_for(started.wait(), timeout=1)
            run.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await run

        self.assertEqual(users.remaining("alice"), 1)

        # Cadangan yang tertinggal akan membuat tugas ini menunggu selamanya.
        block = False
        with self.assertLogs("task_scheduler.async_executor", level="INFO"):
            await run_due(scheduler, [self.sync])

        self.assertEqual(completed, ["sync"])
        self.assertEqual(users.remaining("alice"), 0)

    async def test_unknown_user_logs_warning_and_does_not_block_valid_tasks(self):
        users = UserManager({"bob": 1})
        received = []

        async def handler(task):
            received.append(task)

        unknown = make_task("unknown", "sync")
        scheduler = AsyncScheduler(users, AsyncTaskExecutor(handler))
        with self.assertLogs("task_scheduler.async_scheduler", level="WARNING") as logs:
            await run_due(scheduler, [unknown, self.backup])

        self.assertEqual(received, [self.backup])
        self.assertEqual(len(logs.records), 1)
        self.assertIn("not registered", logs.records[0].getMessage())


if __name__ == "__main__":
    unittest.main()
