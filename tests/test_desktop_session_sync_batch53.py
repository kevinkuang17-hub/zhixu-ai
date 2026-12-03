import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class DesktopSessionSyncSecurityBatch53Tests(unittest.TestCase):
    def test_desktop_reuses_same_persistent_web_session_without_local_password_storage(self):
        desktop = (ROOT / "desktop" / "main.js").read_text(encoding="utf-8")
        self.assertIn("const DESKTOP_SESSION_PARTITION = 'persist:zhixu-ai-desktop'", desktop)
        self.assertIn("partition: DESKTOP_SESSION_PARTITION", desktop)
        self.assertIn("win.webContents.session.cookies", desktop)
        self.assertNotIn("password:", desktop.lower())
        self.assertNotIn("passwordHash", desktop)
        self.assertNotIn("localStorage.setItem('password'", desktop)

    def test_password_or_security_revision_change_invalidates_desktop_web_session(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def _idle_gate():")
        end = source.index("\n\n@app.before_request", start)
        gate = source[start:end]
        for marker in (
            "current_user.password_changed_at",
            "session.get('zhixu_password_stamp')",
            "current_user.security_revision",
            "session.get('zhixu_security_revision')",
            "current_user.is_active",
            "logout_user()",
            "session.clear()",
            "X-OT-Relogin",
        ):
            self.assertIn(marker, gate)

    def test_student_and_parent_password_stamps_are_checked_on_every_request(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        for name, stamp in (
            ("_student_role_gate", "zhixu_student_auth_stamp"),
            ("_parent_role_gate", "zhixu_parent_auth_stamp"),
        ):
            start = source.index("def " + name + "(")
            end = source.index("\n\n@app.before_request", start)
            gate = source[start:end]
            self.assertIn(stamp, gate)
            self.assertIn("current_user.password_changed_at", gate)
            self.assertIn("logout_user()", gate)
            self.assertIn("session.clear()", gate)

    def test_desktop_main_window_blocks_cross_origin_top_level_navigation(self):
        desktop = (ROOT / "desktop" / "main.js").read_text(encoding="utf-8")
        start = desktop.index("function createMainWindow(")
        end = desktop.index("\nfunction createConsentWindow(", start)
        window = desktop[start:end]
        self.assertIn("trustedOrigin = new URL(url).origin", window)
        self.assertIn("webContents.on('will-navigate'", window)
        self.assertIn("destination.origin === trustedOrigin", window)
        self.assertIn("event.preventDefault()", window)
        self.assertIn("shell.openExternal(destination.toString())", window)

    def test_web_password_change_remains_server_authoritative(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("current_user.password_changed_at = A.get_local_now()", source)
        self.assertIn("_set_session_security_stamp(current_user)", source)
        self.assertIn("session['zhixu_password_stamp']", source)
        self.assertNotIn("desktop_password", source)


if __name__ == "__main__":
    unittest.main()
