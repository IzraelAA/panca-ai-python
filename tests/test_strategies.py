from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from task_scheduler.executor import TaskExecutor
from task_scheduler.models import Task
from task_scheduler.scheduler import Scheduler
from task_scheduler.strategies import ActionStrategy, StrategySelector
from task_scheduler.users import UserManager


def make_task(action, target="/data/x"):
    return Task.from_dict({"user": "alice", "time": "12:00", "action": action, "target": target})


class RecordingStrategy(ActionStrategy):
    def __init__(self):
        self.tasks = []

    def execute(self, task):
        self.tasks.append(task)


class StrategySelectorTests(unittest.TestCase):
    def test_builtin_actions_are_simulated_by_their_own_strategy(self):
        selector = StrategySelector()
        for action in ("sync", "backup", "delete"):
            with self.subTest(action=action):
                with self.assertLogs("task_scheduler.strategies", level="INFO") as logs:
                    selector(make_task(action))

                self.assertEqual(len(logs.records), 1)
                message = logs.records[0].getMessage()
                self.assertIn(f"Simulating {action}", message)
                self.assertIn("alice", message)
                self.assertIn("/data/x", message)
                self.assertNotIn("generic", message.lower())

    def test_unregistered_action_falls_back_to_generic_simulation(self):
        with self.assertLogs("task_scheduler.strategies", level="INFO") as logs:
            StrategySelector()(make_task("archive", "/srv/archive"))

        self.assertEqual(len(logs.records), 1)
        message = logs.records[0].getMessage()
        for value in ("generic", "archive", "alice", "/srv/archive"):
            self.assertIn(value, message.lower())

    def test_delete_strategy_leaves_target_untouched(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "keep.txt"
            target.write_text("keep this data")

            with self.assertLogs("task_scheduler.strategies", level="INFO"):
                StrategySelector()(make_task("delete", str(target)))

            self.assertEqual(target.read_text(), "keep this data")

    def test_registered_action_runs_through_unchanged_scheduler(self):
        archive = RecordingStrategy()
        selector = StrategySelector()
        selector.register("archive", archive)
        users = UserManager({"alice": 1})
        task = make_task("archive")

        with self.assertLogs("task_scheduler", level="INFO"):
            Scheduler(users, TaskExecutor(selector)).run_due(
                [task], now=datetime(2026, 11, 30, 12, 0),
            )

        self.assertEqual(archive.tasks, [task])
        self.assertEqual(users.remaining("alice"), 0)

    def test_register_overrides_builtin_strategy(self):
        sync = RecordingStrategy()
        selector = StrategySelector()
        selector.register("sync", sync)
        task = make_task("sync")

        selector(task)

        self.assertEqual(sync.tasks, [task])

    def test_custom_mapping_replaces_builtins_and_is_copied(self):
        archive = RecordingStrategy()
        replacement = RecordingStrategy()
        strategies = {"archive": archive}
        selector = StrategySelector(strategies)
        strategies["archive"] = replacement

        selector(make_task("archive"))
        with self.assertLogs("task_scheduler.strategies", level="INFO") as logs:
            selector(make_task("sync"))

        self.assertEqual(len(archive.tasks), 1)
        self.assertEqual(replacement.tasks, [])
        self.assertIn("generic", logs.records[0].getMessage().lower())

    def test_strategy_failure_is_reported_by_executor(self):
        class FailingStrategy(ActionStrategy):
            def execute(self, task):
                raise RuntimeError("strategy failed")

        selector = StrategySelector({"sync": FailingStrategy()})

        with self.assertLogs("task_scheduler.executor", level="ERROR"):
            result = TaskExecutor(selector).execute(make_task("sync"))

        self.assertIs(result, False)

    def test_strategy_must_implement_execute(self):
        class Incomplete(ActionStrategy):
            pass

        with self.assertRaises(TypeError):
            Incomplete()


if __name__ == "__main__":
    unittest.main()
