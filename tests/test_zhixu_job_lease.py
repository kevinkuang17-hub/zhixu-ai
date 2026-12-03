import unittest
from datetime import datetime

import zhixu_job_lease as leases


class _Result:
    def __init__(self, value=None, rowcount=1):
        self.value = value
        self.rowcount = rowcount
    def scalar_one_or_none(self):
        return self.value


class _Session:
    def __init__(self, current_owner=None, rowcount=1):
        self.current_owner = current_owner
        self.rowcount = rowcount
        self.calls = []
        self.commits = 0
        self.rollbacks = 0
    def execute(self, statement, params):
        sql = str(statement)
        self.calls.append((sql, params))
        if "SELECT owner_token" in sql:
            return _Result(self.current_owner, self.rowcount)
        return _Result(rowcount=self.rowcount)
    def commit(self):
        self.commits += 1
    def rollback(self):
        self.rollbacks += 1


class MySQLJobLeaseContractTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 3, 12, 0, 0)

    def test_acquire_confirms_only_current_owner_and_commits(self):
        session = _Session(current_owner="worker-a")
        self.assertTrue(leases.acquire_lease(session, "github-sync", "worker-a", self.now))
        self.assertEqual(session.commits, 1)
        self.assertEqual(len(session.calls), 3)
        self.assertIn("INSERT IGNORE INTO zhixu_job_lease", session.calls[0][0])
        self.assertIn("expires_at <= :now OR owner_token = :owner_token", session.calls[1][0])
        self.assertEqual(session.calls[0][1]["expires_at"].minute, 4)

    def test_competing_owner_does_not_acquire_live_lease(self):
        session = _Session(current_owner="worker-a")
        self.assertFalse(leases.acquire_lease(session, "github-sync", "worker-b", self.now))
        self.assertEqual(session.commits, 1)

    def test_renew_requires_matching_live_owner(self):
        session = _Session(rowcount=1)
        self.assertTrue(leases.renew_lease(session, "github-sync", "worker-a", self.now, 60))
        self.assertIn("owner_token = :owner_token", session.calls[0][0])
        self.assertIn("expires_at > :now", session.calls[0][0])

    def test_release_is_owner_scoped(self):
        session = _Session(rowcount=0)
        self.assertFalse(leases.release_lease(session, "github-sync", "worker-b"))
        self.assertIn("WHERE lease_key = :lease_key AND owner_token = :owner_token", session.calls[0][0])

    def test_rejects_invalid_lease_ttl_and_identifiers(self):
        session = _Session(current_owner="worker-a")
        with self.assertRaisesRegex(ValueError, "invalid_lease_ttl"):
            leases.acquire_lease(session, "github-sync", "worker-a", self.now, 5)
        with self.assertRaisesRegex(ValueError, "invalid_lease_key"):
            leases.acquire_lease(session, "", "worker-a", self.now)
        self.assertEqual(session.calls, [])

    def test_db_errors_rollback(self):
        class Broken(_Session):
            def execute(self, *_args, **_kwargs):
                raise RuntimeError("db unavailable")
        session = Broken()
        with self.assertRaisesRegex(RuntimeError, "db unavailable"):
            leases.acquire_lease(session, "github-sync", "worker-a", self.now)
        self.assertEqual(session.rollbacks, 1)


if __name__ == "__main__":
    unittest.main()
