from copy import deepcopy
from datetime import datetime
from pathlib import Path
import logging
import runpy
import subprocess
import sys
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "import datetime.py"


class RecordingHandler(logging.Handler):
    """Simpan log asli untuk memeriksa bahwa validasi gagal sebelum eksekusi."""

    def __init__(self):
        super().__init__()
        self.records = []

    def emit(self, record):
        self.records.append(record)


class EntryPointTests(unittest.TestCase):
    def setUp(self):
        self.run_demo = runpy.run_path(str(SCRIPT))["run"]
        self.now = datetime(2026, 11, 30, 12, 0)
        self.config = {
            "users": {"carol": 1},
            "tasks": [
                {"user": "carol", "time": "12:00", "action": "sync", "target": "/custom/first"},
                {"user": "carol", "time": "12:00", "action": "backup", "target": "/custom/second"},
            ],
        }

    def test_default_configuration_runs_all_three_original_tasks(self):
        with self.assertLogs("task_scheduler", level="INFO") as logs:
            self.run_demo(now=self.now)

        successes = [
            record.getMessage() for record in logs.records
            if "succeeded" in record.getMessage()
        ]
        self.assertEqual(len(successes), 3)
        for message, expected in zip(successes, (
            ("alice", "sync", "/data/x"),
            ("bob", "backup", "/srv/y"),
            ("alice", "delete", "/tmp/z"),
        )):
            for value in expected:
                self.assertIn(value, message)

    def test_default_run_simulates_each_action_with_its_strategy(self):
        with self.assertLogs("task_scheduler.strategies", level="INFO") as logs:
            self.run_demo(now=self.now)

        messages = [record.getMessage() for record in logs.records]
        self.assertEqual(len(messages), 3)
        for message, (action, target) in zip(messages, (
            ("sync", "/data/x"),
            ("backup", "/srv/y"),
            ("delete", "/tmp/z"),
        )):
            self.assertIn(f"Simulating {action}", message)
            self.assertIn(target, message)

    def test_custom_quota_allows_first_task_and_skips_second(self):
        with self.assertLogs("task_scheduler", level="INFO") as logs:
            self.run_demo(self.config, now=self.now)

        successes = [
            record.getMessage() for record in logs.records
            if "succeeded" in record.getMessage()
        ]
        self.assertEqual(len(successes), 1)
        for value in ("carol", "sync", "/custom/first"):
            self.assertIn(value, successes[0])
        warnings = [record for record in logs.records if record.levelno == logging.WARNING]
        self.assertEqual(len(warnings), 1)
        for value in ("carol", "backup", "quota"):
            self.assertIn(value, warnings[0].getMessage())

    def test_input_configuration_is_not_mutated(self):
        before = deepcopy(self.config)

        with self.assertLogs("task_scheduler", level="INFO"):
            self.run_demo(self.config, now=self.now)

        self.assertEqual(self.config, before)

    def test_each_run_starts_with_fresh_quota(self):
        with self.assertLogs("task_scheduler", level="INFO") as logs:
            self.run_demo(self.config, now=self.now)
            self.run_demo(self.config, now=self.now)

        successes = [record for record in logs.records if "succeeded" in record.getMessage()]
        warnings = [record for record in logs.records if record.levelno == logging.WARNING]
        self.assertEqual(len(successes), 2)
        self.assertEqual(len(warnings), 2)

    def test_invalid_later_task_prevents_any_execution(self):
        self.config["tasks"][1]["time"] = "24:00"
        logger = logging.getLogger("task_scheduler")
        handler = RecordingHandler()
        original_level = logger.level
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        self.addCleanup(handler.close)
        self.addCleanup(logger.removeHandler, handler)
        self.addCleanup(logger.setLevel, original_level)

        with self.assertRaisesRegex(ValueError, "time"):
            self.run_demo(self.config, now=self.now)

        self.assertEqual(handler.records, [])

    def test_loading_script_leaves_logging_configuration_to_caller(self):
        # Proses terpisah memastikan konfigurasi logger dari tes lain tidak menutupi masalah.
        result = subprocess.run(
            [sys.executable, "-c", (
                "import logging, runpy, sys\n"
                "runpy.run_path(sys.argv[1])\n"
                "print(logging.getLogger().level)\n"
                "print(len(logging.getLogger().handlers))\n"
            ), str(SCRIPT)],
            cwd=SCRIPT.parent,
            capture_output=True,
            text=True,
            check=True,
        )

        self.assertEqual(result.stdout, "30\n0\n")
        self.assertEqual(result.stderr, "")


if __name__ == "__main__":
    unittest.main()
