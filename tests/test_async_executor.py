import asyncio
import logging
import unittest

from task_scheduler.async_executor import AsyncTaskExecutor
from task_scheduler.models import Task


class AsyncTaskExecutorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.task = Task.from_dict({
            "user": "alice",
            "time": "12:00",
            "action": "sync",
            "target": "/data/x",
        })

    async def test_default_executor_logs_start_and_success_at_info(self):
        with self.assertLogs("task_scheduler.async_executor", level="INFO") as logs:
            result = await AsyncTaskExecutor().execute(self.task)

        self.assertIs(result, True)
        self.assertEqual([record.levelno for record in logs.records], [logging.INFO] * 2)
        self.assertIn("start", logs.records[0].getMessage().lower())
        self.assertIn("succeeded", logs.records[1].getMessage().lower())
        for record in logs.records:
            for value in ("alice", "sync", "/data/x"):
                self.assertIn(value, record.getMessage())

    async def test_async_handler_is_awaited_with_the_task(self):
        received = []

        async def handler(task):
            await asyncio.sleep(0)
            received.append(task)

        with self.assertLogs("task_scheduler.async_executor", level="INFO"):
            result = await AsyncTaskExecutor(handler).execute(self.task)

        self.assertIs(result, True)
        self.assertEqual(received, [self.task])

    async def test_handler_exception_returns_false_and_logs_error_with_traceback(self):
        async def fail(task):
            raise RuntimeError("handler failed")

        with self.assertLogs("task_scheduler.async_executor", level="INFO") as logs:
            result = await AsyncTaskExecutor(fail).execute(self.task)

        self.assertIs(result, False)
        self.assertEqual(
            [record.levelno for record in logs.records],
            [logging.INFO, logging.ERROR],
        )
        self.assertIs(logs.records[-1].exc_info[0], RuntimeError)
        self.assertIn("handler failed", logs.output[-1])

    async def test_cancellation_is_logged_and_propagated_instead_of_reported_as_failure(self):
        async def cancelled(task):
            raise asyncio.CancelledError

        with self.assertLogs("task_scheduler.async_executor", level="INFO") as logs:
            with self.assertRaises(asyncio.CancelledError):
                await AsyncTaskExecutor(cancelled).execute(self.task)

        self.assertEqual(
            [record.levelno for record in logs.records],
            [logging.INFO, logging.WARNING],
        )
        self.assertIn("cancelled", logs.records[-1].getMessage().lower())


if __name__ == "__main__":
    unittest.main()
