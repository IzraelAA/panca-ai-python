from datetime import datetime
import logging
import unittest
from unittest.mock import patch

from task_scheduler.executor import TaskExecutor
from task_scheduler.models import Task
from task_scheduler.scheduler import Scheduler
from task_scheduler.users import UserManager


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.tasks = [
            Task.from_dict(data)
            for data in (
                {"user": "alice", "time": "12:00", "action": "sync", "target": "/data/x"},
                {"user": "bob", "time": "12:00", "action": "backup", "target": "/srv/y"},
                {"user": "alice", "time": "12:00", "action": "delete", "target": "/tmp/z"},
            )
        ]
        self.now = datetime(2026, 11, 30, 12, 0, 30)

    def test_due_tasks_run_in_configuration_order_ignoring_seconds(self):
        users = UserManager({"alice": 3, "bob": 5})
        actions = []
        scheduler = Scheduler(users, TaskExecutor(lambda task: actions.append(task.action)))

        scheduler.run_due(iter(self.tasks), now=self.now)

        self.assertEqual(actions, ["sync", "backup", "delete"])
        self.assertEqual(users.remaining("alice"), 1)
        self.assertEqual(users.remaining("bob"), 4)

    def test_other_minutes_or_hours_leave_all_quotas_untouched(self):
        for now in (datetime(2026, 11, 30, 12, 1), datetime(2026, 11, 30, 13, 0)):
            with self.subTest(now=now):
                users = UserManager({"alice": 3, "bob": 5})
                received = []
                scheduler = Scheduler(users, TaskExecutor(received.append))

                scheduler.run_due(self.tasks, now=now)

                self.assertEqual(received, [])
                self.assertEqual(users.remaining("alice"), 3)
                self.assertEqual(users.remaining("bob"), 5)

    def test_exhausted_quota_logs_warning_and_continues_with_next_user(self):
        users = UserManager({"alice": 1, "bob": 5})
        actions = []
        scheduler = Scheduler(users, TaskExecutor(lambda task: actions.append(task.action)))
        # Letakkan tugas Bob setelah tugas yang dilewati untuk menguji kelanjutan loop.
        tasks = [self.tasks[0], self.tasks[2], self.tasks[1]]

        with self.assertLogs("task_scheduler.scheduler", level="WARNING") as logs:
            scheduler.run_due(tasks, now=self.now)

        self.assertEqual(actions, ["sync", "backup"])
        self.assertEqual(users.remaining("alice"), 0)
        self.assertEqual(users.remaining("bob"), 4)
        self.assertEqual(len(logs.records), 1)
        self.assertEqual(logs.records[0].levelno, logging.WARNING)
        self.assertIn("alice", logs.records[0].getMessage())
        self.assertIn("quota", logs.records[0].getMessage().lower())

    def test_unknown_user_logs_warning_and_does_not_block_valid_tasks(self):
        unknown = Task.from_dict({
            "user": "unknown", "time": "12:00", "action": "sync", "target": "/unknown",
        })
        users = UserManager({"bob": 5})
        received = []
        scheduler = Scheduler(users, TaskExecutor(received.append))

        with self.assertLogs("task_scheduler.scheduler", level="WARNING") as logs:
            scheduler.run_due([unknown, self.tasks[1]], now=self.now)

        self.assertEqual(received, [self.tasks[1]])
        self.assertIsNone(users.remaining("unknown"))
        self.assertEqual(users.remaining("bob"), 4)
        self.assertEqual(len(logs.records), 1)
        self.assertEqual(logs.records[0].levelno, logging.WARNING)
        self.assertIn("unknown", logs.records[0].getMessage())
        self.assertIn("not registered", logs.records[0].getMessage().lower())

    def test_failure_preserves_quota_for_next_task_of_same_user(self):
        users = UserManager({"alice": 1})
        attempts = []
        completed = []

        def handler(task):
            attempts.append(task.action)
            if task.action == "sync":
                raise RuntimeError("sync failed")
            completed.append(task.action)

        scheduler = Scheduler(users, TaskExecutor(handler))
        with self.assertLogs("task_scheduler.executor", level="ERROR"):
            scheduler.run_due([self.tasks[0], self.tasks[2]], now=self.now)

        self.assertEqual(attempts, ["sync", "delete"])
        self.assertEqual(completed, ["delete"])
        self.assertEqual(users.remaining("alice"), 0)

    def test_repeated_runs_reuse_remaining_quota_in_same_minute(self):
        users = UserManager({"alice": 2})
        received = []
        scheduler = Scheduler(users, TaskExecutor(received.append))

        with self.assertLogs("task_scheduler.scheduler", level="WARNING"):
            for _ in range(3):
                scheduler.run_due([self.tasks[0]], now=self.now)

        self.assertEqual(received, [self.tasks[0], self.tasks[0]])
        self.assertEqual(users.remaining("alice"), 0)

    def test_default_clock_is_read_once_even_when_a_minute_rolls_over(self):
        users = UserManager({"alice": 3, "bob": 5})
        actions = []
        scheduler = Scheduler(users, TaskExecutor(lambda task: actions.append(task.action)))

        # Jika waktu dibaca lagi di dalam loop, tugas berikutnya akan terlewat.
        with patch("task_scheduler.scheduler.datetime") as clock:
            clock.now.side_effect = [
                datetime(2026, 11, 30, 12, 0, 59),
                datetime(2026, 11, 30, 12, 1),
            ]
            scheduler.run_due(self.tasks)

        self.assertEqual(actions, ["sync", "backup", "delete"])
        clock.now.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
