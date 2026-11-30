"""In-memory quotas and successful execution counts per user."""

from typing import Mapping, Optional


class UserManager:
    def __init__(self, quotas: Mapping[str, int]):
        self._quotas = dict(quotas)
        for user, quota in self._quotas.items():
            if isinstance(quota, bool) or not isinstance(quota, int) or quota < 0:
                raise ValueError(f"quota for {user!r} must be a nonnegative integer")
        self._executed = {user: 0 for user in self._quotas}

    def remaining(self, user: str) -> Optional[int]:
        """Return the remaining quota, or None for an unregistered user."""
        if user not in self._quotas:
            return None
        return self._quotas[user] - self._executed[user]

    def record_success(self, user: str) -> None:
        """Consume one quota unit after a successful execution."""
        remaining = self.remaining(user)
        if remaining is None:
            raise KeyError(user)
        if remaining == 0:
            raise ValueError(f"quota exhausted for {user!r}")
        self._executed[user] += 1
