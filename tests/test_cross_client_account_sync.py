import ast
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CrossClientAccountSyncContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models_source = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        cls.sys_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.app_source = (ROOT / "lq_app.py").read_text(encoding="utf-8")
        cls.base_source = (ROOT / "templates" / "base.html").read_text(encoding="utf-8")
        cls.chrome_source = (ROOT / "chrome-extension" / "ai-grading-extension" / "background.js").read_text(encoding="utf-8")
        cls.content_source = (ROOT / "chrome-extension" / "ai-grading-extension" / "content.js").read_text(encoding="utf-8")
        cls.manifest = json.loads((ROOT / "chrome-extension" / "ai-grading-extension" / "manifest.json").read_text(encoding="utf-8"))
        cls.models_tree = ast.parse(cls.models_source)
        cls.sys_tree = ast.parse(cls.sys_source)
        cls.app_tree = ast.parse(cls.app_source)
        cls.model_classes = {n.name: n for n in ast.walk(cls.models_tree) if isinstance(n, ast.ClassDef)}
        cls.sys_functions = {n.name: n for n in ast.walk(cls.sys_tree) if isinstance(n, ast.FunctionDef)}
        cls.app_functions = {n.name: n for n in ast.walk(cls.app_tree) if isinstance(n, ast.FunctionDef)}

    @staticmethod
    def source(src, tree, functions, name):
        return ast.get_source_segment(src, functions[name])

    def test_user_and_device_have_separate_profile_and_security_revisions(self):
        user = self.source(self.models_source, self.models_tree, self.model_classes, "User")
        device = self.source(self.models_source, self.models_tree, self.model_classes, "LqDevice")
        self.assertIn("sync_revision", user)
        self.assertIn("security_revision", user)
        self.assertIn("owner_security_revision", device)

    def test_user_security_change_revokes_trusted_devices_and_grading_tokens(self):
        self.assertIn("_track_user_sync_revision", self.models_source)
        listener = self.models_source.split("def _track_user_sync_revision", 1)[1].split("\n\n", 1)[0]
        self.assertIn("password_hash", listener)
        self.assertIn("permissions", listener)
        self.assertIn("TrustDevice.__table__.delete()", listener)
        self.assertIn("GradingApiToken.__table__.update()", listener)

    def test_school_and_learning_data_changes_bump_related_accounts(self):
        for name in ("_sync_student_profile_update", "_sync_school_membership_update",
                     "_sync_parent_link_update", "_sync_school_class_update",
                     "_sync_school_update", "_sync_pet_profile_change",
                     "_sync_learning_plan_change"):
            self.assertIn("def " + name, self.models_source)

    def test_guardian_link_changes_refresh_student_without_revoking_student_session(self):
        listener = self.models_source.split("def _sync_parent_link_insert_delete", 1)[1].split("\n\n", 1)[0]
        self.assertIn("_bump_account_sync(connection, [target.parent_user_id], security=True)", listener)
        self.assertIn("_bump_account_sync(connection, student_users, security=False)", listener)

    def test_sessions_are_invalidated_by_password_or_security_revision_changes(self):
        finish = self.source(self.sys_source, self.sys_tree, self.sys_functions, "_finish_login")
        gate = self.source(self.sys_source, self.sys_tree, self.sys_functions, "_idle_gate")
        self.assertIn("_set_session_security_stamp", finish)
        self.assertIn("zhixu_password_stamp", gate)
        self.assertIn("zhixu_security_revision", gate)

    def test_web_and_electron_clients_poll_and_reload_changed_account_data(self):
        self.assertIn("/api/v1/client/sync", self.base_source)
        self.assertIn("syncAccount", self.base_source)
        self.assertIn("location.reload()", self.base_source)
        self.assertIn("45", self.base_source)

    def test_chrome_extension_polls_bearer_sync_and_surfaces_revocation(self):
        self.assertIn("/api/grading/client-sync", self.chrome_source)
        self.assertIn("zhixu-account-sync", self.chrome_source)
        self.assertIn("alarms", self.manifest["permissions"])
        self.assertIn("reauth_required", self.content_source)
        self.assertIn("重新生成访问令牌", self.content_source)

    def test_lockquiz_device_pairing_is_bound_to_owner_security_revision(self):
        auth = self.source(self.app_source, self.app_tree, self.app_functions, "_lq_device_auth")
        pair = self.source(self.app_source, self.app_tree, self.app_functions, "lq_api_pair")
        sync = self.source(self.app_source, self.app_tree, self.app_functions, "lq_api_sync")
        self.assertIn("owner_security_revision", auth)
        self.assertIn("owner.security_revision", auth)
        self.assertIn("owner_security_revision", pair)
        self.assertIn("account_sync", sync)

    def test_sync_payload_never_contains_password_or_totp_secrets(self):
        payload = self.source(self.sys_source, self.sys_tree, self.sys_functions, "_account_sync_payload")
        self.assertNotIn("password_hash", payload)
        self.assertNotIn("login_totp_secret", payload)
        self.assertNotIn("token_hash", payload)
        self.assertIn("sync_revision", payload)
        self.assertIn("permissions", payload)


if __name__ == "__main__":
    unittest.main()
