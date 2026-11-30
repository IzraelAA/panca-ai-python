"""Task data and validation of task configuration."""

from dataclasses import dataclass
from datetime import time
import re
from typing import Mapping


@dataclass(frozen=True)
class Task:
    user: str
    scheduled_time: time
    action: str
    target: str

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> "Task":
        """Build a task from nonblank text fields and a strict HH:MM time."""
        values = {}
        for field in ("user", "time", "action", "target"):
            value = data.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field} must be a non-empty string")
            values[field] = value

        raw_time = values["time"]
        if re.fullmatch(r"[0-9]{2}:[0-9]{2}", raw_time) is None:
            raise ValueError("time must use the HH:MM format")
        try:
            scheduled_time = time(int(raw_time[:2]), int(raw_time[3:]))
        except ValueError as error:
            raise ValueError("time must be a valid HH:MM time") from error

        return cls(
            user=values["user"],
            scheduled_time=scheduled_time,
            action=values["action"],
            target=values["target"],
        )
