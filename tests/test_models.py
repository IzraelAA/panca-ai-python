from dataclasses import FrozenInstanceError
from datetime import time
from types import MappingProxyType
import unittest

from task_scheduler.models import Task


class TaskTests(unittest.TestCase):
    def setUp(self):
        self.data = {
            "user": "alice",
            "time": "12:00",
            "action": "sync",
            "target": "/data/x",
        }

    def test_from_dict_converts_time_and_preserves_other_fields(self):
        task = Task.from_dict(self.data)

        self.assertEqual(task.user, "alice")
        self.assertEqual(task.scheduled_time, time(12, 0))
        self.assertEqual(task.action, "sync")
        self.assertEqual(task.target, "/data/x")

    def test_missing_fields_raise_value_error_naming_the_field(self):
        for field in self.data:
            with self.subTest(field=field):
                data = self.data.copy()
                del data[field]
                with self.assertRaisesRegex(ValueError, field):
                    Task.from_dict(data)

    def test_fields_reject_blank_or_non_string_values(self):
        for field in self.data:
            for value in ("", " \t\n", None, 12, True):
                with self.subTest(field=field, value=value):
                    data = dict(self.data, **{field: value})
                    with self.assertRaisesRegex(ValueError, field):
                        Task.from_dict(data)

    def test_time_requires_exact_hh_mm_and_valid_clock_values(self):
        for value in (
            "9:00", "12:0", "24:00", "12:60", "-1:00", "12:00:00",
            " 12:00", "12:00 ", "12:00\n", "１２:００", "noon",
        ):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "time"):
                    Task.from_dict(dict(self.data, time=value))

    def test_time_accepts_midnight_and_last_minute_of_day(self):
        for value, expected in (("00:00", time(0, 0)), ("23:59", time(23, 59))):
            with self.subTest(value=value):
                self.assertEqual(
                    Task.from_dict(dict(self.data, time=value)).scheduled_time,
                    expected,
                )

    def test_from_dict_accepts_read_only_mapping_without_mutating_input(self):
        before = self.data.copy()

        Task.from_dict(MappingProxyType(self.data))

        self.assertEqual(self.data, before)

    def test_task_fields_cannot_be_reassigned(self):
        task = Task.from_dict(self.data)
        replacements = {
            "user": "bob",
            "scheduled_time": time(13, 0),
            "action": "backup",
            "target": "/srv/y",
        }
        for field, value in replacements.items():
            with self.subTest(field=field):
                with self.assertRaises(FrozenInstanceError):
                    setattr(task, field, value)


if __name__ == "__main__":
    unittest.main()
