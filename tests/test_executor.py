from pathlib import Path
from tempfile import TemporaryDirectory
import logging
import unittest

from task_scheduler.executor import TaskExecutor
from task_scheduler.models import Task


class TaskExecutorTests(unittest.TestCase):
    def setUp(self):
        self.task = Task.from_dict({
            "user": "alice",
            "time": "12:00",
            "action": "sync",
            "target": "/data/x",
        })

    def test_default_executor_logs_start_and_success_at_info(self):
        with self.assertLogs("task_scheduler.executor", level="INFO") as logs:
            result = TaskExecutor().execute(self.task)

        self.assertIs(result, True)
        self.assertEqual(len(logs.records), 2)
        self.assertIn("start", logs.records[0].getMessage().lower())
        self.assertRegex(logs.records[1].getMessage().lower(), r"success|succeed")
        for record in logs.records:
            self.assertEqual(record.levelno, logging.INFO)
            for value in ("alice", "sync", "/data/x"):
                self.assertIn(value, record.getMessage())

    def test_custom_handler_receives_the_configured_task_once(self):
        received = []

        with self.assertLogs("task_scheduler.executor", level="INFO") as logs:
            result = TaskExecutor(handler=received.append).execute(self.task)

        self.assertIs(result, True)
        self.assertEqual(received, [self.task])
        self.assertIs(received[0], self.task)
        self.assertRegex(logs.records[-1].getMessage().lower(), r"success|succeed")

    def test_handler_exception_returns_false_and_logs_error_with_traceback(self):
        def fail(task):
            raise RuntimeError("handler failed")

        with self.assertLogs("task_scheduler.executor", level="INFO") as logs:
            result = TaskExecutor(handler=fail).execute(self.task)

        self.assertIs(result, False)
        self.assertEqual(
            [record.levelno for record in logs.records],
            [logging.INFO, logging.ERROR],
        )
        error = logs.records[-1]
        self.assertIs(error.exc_info[0], RuntimeError)
        self.assertIsNotNone(error.exc_info[2])
        self.assertIn("Traceback", logs.output[-1])
        self.assertIn("handler failed", logs.output[-1])
        for value in ("alice", "sync", "/data/x"):
            self.assertIn(value, error.getMessage())

    def test_default_delete_action_only_simulates_execution(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "keep.txt"
            target.write_text("keep this data")
            task = Task.from_dict({
                "user": "alice",
                "time": "12:00",
                "action": "delete",
                "target": str(target),
            })

            with self.assertLogs("task_scheduler.executor", level="INFO"):
                result = TaskExecutor().execute(task)

            self.assertIs(result, True)
            self.assertEqual(target.read_text(), "keep this data")


if __name__ == "__main__":
    unittest.main()
