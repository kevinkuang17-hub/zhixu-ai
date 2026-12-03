import io
import json
import unittest
from datetime import datetime, timezone

import zhixu_github_sync as sync


class _Response:
    def __init__(self, body):
        self.body = body
    def __enter__(self):
        return self
    def __exit__(self, *_args):
        return False
    def read(self, size=-1):
        return self.body[:size] if size >= 0 else self.body


class GitHubSyncHelperTests(unittest.TestCase):
    def test_request_is_pinned_to_github_api_and_has_bounded_timeout(self):
        captured = {}
        def opener(request, timeout):
            captured["url"] = request.full_url
            captured["timeout"] = timeout
            captured["headers"] = dict(request.header_items())
            return _Response(b'{"ok":true}')

        payload = sync.fetch_github_json(
            "owner/repo", "/pulls/12", "test-token", opener=opener
        )
        self.assertEqual(payload, {"ok": True})
        self.assertEqual(captured["url"], "https://api.github.com/repos/owner/repo/pulls/12")
        self.assertEqual(captured["timeout"], 8)
        self.assertIn("Bearer test-token", captured["headers"].values())

    def test_rejects_repository_and_path_injection_before_network(self):
        def never_open(*_args, **_kwargs):
            self.fail("network opener must not be called")
        for repo, path in (
            ("owner/repo?x=1", "/pulls/1"),
            ("owner/repo", "//evil.example/path"),
            ("owner/repo", "/pulls/1\nHost: evil.example"),
        ):
            with self.subTest(repo=repo, path=path):
                with self.assertRaises(ValueError):
                    sync.fetch_github_json(repo, path, opener=never_open)

    def test_response_size_is_capped(self):
        def opener(_request, timeout):
            return _Response(b"x" * (sync.MAX_RESPONSE_BYTES + 1))
        with self.assertRaisesRegex(ValueError, "github_response_too_large"):
            sync.fetch_github_json("owner/repo", "/pulls/1", opener=opener)

    def test_latest_actions_run_is_selected_by_created_at(self):
        sha = "a" * 40
        pr = {
            "head": {"sha": sha},
            "state": "closed",
            "merged": True,
            "updated_at": "2026-12-03T10:00:00Z",
        }
        workflows = {"workflow_runs": [
            {"created_at": "2026-12-02T10:00:00Z", "status": "completed",
             "conclusion": "failure", "html_url": "https://github.com/owner/repo/actions/runs/1"},
            {"created_at": "2026-12-03T10:01:00Z", "status": "completed",
             "conclusion": "success", "html_url": "https://github.com/owner/repo/actions/runs/2"},
        ]}
        result = sync.build_sync_snapshot(pr, workflows)
        self.assertEqual(result["github_pr_state"], "merged")
        self.assertEqual(result["github_head_sha"], sha)
        self.assertEqual(result["github_ci_status"], "success")
        self.assertEqual(result["github_ci_url"], "https://github.com/owner/repo/actions/runs/2")
        self.assertIsInstance(result["github_pr_updated_at"], datetime)

    def test_queued_run_and_empty_runs_are_handled_without_fabricated_success(self):
        pr = {"head": {"sha": "b" * 40}, "state": "open", "merged": False}
        queued = sync.build_sync_snapshot(pr, {"workflow_runs": [
            {"status": "in_progress", "html_url": "https://github.com/owner/repo/actions/runs/3"}
        ]})
        empty = sync.build_sync_snapshot(pr, {"workflow_runs": []})
        self.assertEqual(queued["github_ci_status"], "in_progress")
        self.assertEqual(empty["github_ci_status"], "unknown")
        self.assertIsNone(empty["github_ci_url"])

    def test_rejects_invalid_sha_and_workflow_shapes(self):
        with self.assertRaisesRegex(ValueError, "invalid_github_pr_response"):
            sync.build_sync_snapshot({"head": {"sha": "not-a-sha"}, "state": "open"}, {})
        with self.assertRaisesRegex(ValueError, "invalid_github_workflow_response"):
            sync.build_sync_snapshot({"head": {"sha": "c" * 40}, "state": "open"}, {"workflow_runs": {}})

    def test_rejects_external_actions_links(self):
        result = sync.build_sync_snapshot(
            {"head": {"sha": "d" * 40}, "state": "open"},
            {"workflow_runs": [{"status": "completed", "conclusion": "success",
                                "html_url": "https://github.attacker.example/fake"}]},
        )
        self.assertEqual(result["github_ci_status"], "success")
        self.assertIsNone(result["github_ci_url"])


if __name__ == "__main__":
    unittest.main()
