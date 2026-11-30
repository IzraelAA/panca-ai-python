from types import MappingProxyType
import unittest

from task_scheduler.users import UserManager


class UserManagerTests(unittest.TestCase):
    def setUp(self):
        self.quotas = {"alice": 1, "bob": 5, "carol": 0}
        self.users = UserManager(self.quotas)

    def test_success_consumes_one_unit_for_only_that_user(self):
        self.assertEqual(self.users.remaining("alice"), 1)

        self.users.record_success("alice")

        self.assertEqual(self.users.remaining("alice"), 0)
        self.assertEqual(self.users.remaining("bob"), 5)
        self.assertEqual(self.quotas, {"alice": 1, "bob": 5, "carol": 0})

    def test_repeated_successes_accumulate(self):
        for expected in (4, 3, 2, 1, 0):
            self.users.record_success("bob")
            self.assertEqual(self.users.remaining("bob"), expected)

    def test_success_after_quota_exhaustion_raises_without_changing_balance(self):
        self.users.record_success("alice")

        with self.assertRaises(ValueError):
            self.users.record_success("alice")

        self.assertEqual(self.users.remaining("alice"), 0)
        self.assertEqual(self.users.remaining("bob"), 5)

    def test_zero_quota_is_accepted_but_cannot_record_success(self):
        self.assertEqual(self.users.remaining("carol"), 0)

        with self.assertRaises(ValueError):
            self.users.record_success("carol")

        self.assertEqual(self.users.remaining("carol"), 0)

    def test_unknown_user_has_no_quota_and_cannot_record_success(self):
        self.assertIsNone(self.users.remaining("unknown"))

        with self.assertRaises(KeyError):
            self.users.record_success("unknown")

        self.assertIsNone(self.users.remaining("unknown"))
        self.assertEqual(self.users.remaining("alice"), 1)

    def test_invalid_quotas_are_rejected(self):
        for quota in (-1, 1.5, True, False, "1", None):
            with self.subTest(quota=quota):
                with self.assertRaises(ValueError):
                    UserManager({"alice": quota})

    def test_quota_configuration_is_copied(self):
        self.quotas["alice"] = 100
        self.quotas["new"] = 10
        del self.quotas["bob"]

        self.assertEqual(self.users.remaining("alice"), 1)
        self.assertEqual(self.users.remaining("bob"), 5)
        self.assertIsNone(self.users.remaining("new"))

    def test_read_only_quota_mapping_is_supported(self):
        users = UserManager(MappingProxyType({"alice": 1}))

        users.record_success("alice")

        self.assertEqual(users.remaining("alice"), 0)

    def test_managers_keep_independent_usage(self):
        another = UserManager(self.quotas)

        self.users.record_success("alice")

        self.assertEqual(another.remaining("alice"), 1)


if __name__ == "__main__":
    unittest.main()
