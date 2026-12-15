import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DesktopPackagingTests(unittest.TestCase):
    def test_runtime_icon_is_included_in_electron_package(self):
        package = json.loads((ROOT / "desktop/package.json").read_text(encoding="utf-8"))
        files = package["build"]["files"]
        self.assertIn("build/icon.png", files)
        self.assertIn("build/icon.ico", files)
        self.assertTrue((ROOT / "desktop/build/icon.ico").is_file())
        self.assertTrue((ROOT / "desktop/build/icon.png").is_file())

    def test_nsis_directory_page_uses_product_subfolder_and_preserves_user_data(self):
        package = json.loads((ROOT / "desktop/package.json").read_text(encoding="utf-8"))
        build = package["build"]
        nsis = build["nsis"]

        # Use oneClick single-directory overwrite so reinstalling or auto-updating
        # always replaces the existing copy cleanly without creating duplicate installs.
        self.assertTrue(nsis["oneClick"])
        self.assertFalse(nsis["allowToChangeInstallationDirectory"])
        self.assertEqual(build["productName"], "知序 AI 电脑学习助手")
        self.assertFalse(nsis["perMachine"])
        self.assertTrue(nsis["createDesktopShortcut"])
        self.assertTrue(nsis["createStartMenuShortcut"])
        self.assertFalse(nsis["deleteAppDataOnUninstall"])
        self.assertEqual(build["appId"], "cc.zhixu.ai")

    def test_nsis_uses_unicode_rtf_license(self):
        package = json.loads((ROOT / "desktop/package.json").read_text(encoding="utf-8"))
        license_path = package["build"]["nsis"]["license"]
        self.assertEqual(license_path, "build/license.rtf")
        rtf = (ROOT / "desktop" / license_path).read_text(encoding="ascii")
        self.assertTrue(rtf.startswith(r"{\rtf1"))
        self.assertIn(r"\u", rtf)
        self.assertIn(r"\fcharset134", rtf)
        self.assertNotRegex(rtf, r"[\x80-\uffff]")

    def test_unicode_rtf_matches_utf8_license_text_and_has_no_stale_version(self):
        package = json.loads((ROOT / "desktop/package.json").read_text(encoding="utf-8"))
        license_path = package["build"]["nsis"]["license"]
        rtf = (ROOT / "desktop" / license_path).read_text(encoding="ascii")
        source = (ROOT / "desktop/build/license.txt").read_text(encoding="utf-8")
        self.assertIn("版本：随安装包版本", source)
        self.assertNotIn("V0.7.0", source)
        body = rtf.split(r"\viewkind4\lang2052\f0\fs20\sa120", 1)[1]
        decoded = re.sub(
            r"\\u(-?\d+)\?",
            lambda match: chr(int(match.group(1)) % 65536),
            body,
        )
        decoded = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", decoded)
        decoded = re.sub(r"[{}\s]", "", decoded)
        self.assertEqual(decoded, re.sub(r"\s", "", source))

    def test_optional_icon_failure_does_not_crash_consent_window(self):
        source = (ROOT / "desktop/main.js").read_text(encoding="utf-8")
        self.assertIn("if (fs.existsSync(ICON_PNG))", source)
        self.assertIn("const logoMarkup = logo ?", source)
        self.assertIn("brand-fallback", source)
        self.assertIn("dialog.showErrorBox(readConfig().locale === 'en' ? 'Zhixu AI failed to start' : '知序 AI 启动失败'", source)

    def test_all_desktop_platform_builds_are_in_release_workflow(self):
        workflow = (ROOT / ".github/workflows/ci-cd.yml").read_text(encoding="utf-8")
        self.assertIn("build-desktop-other:", workflow)
        self.assertIn("platform: mac", workflow)
        self.assertIn("platform: linux", workflow)
        self.assertIn("release/macos/*", workflow)
        self.assertIn("release/linux/*", workflow)


    def test_web_templates_load_bilingual_language_switcher(self):
        base = (ROOT / "templates/base.html").read_text(encoding="utf-8")
        auth = (ROOT / "templates/auth_base.html").read_text(encoding="utf-8")
        i18n = (ROOT / "static/zhixu_i18n.js").read_text(encoding="utf-8")
        self.assertIn("data-zhixu-language", base)
        self.assertIn("data-zhixu-language", auth)
        self.assertIn("zhixu_i18n.js", base)
        self.assertIn("zhixu_i18n.js", auth)
        self.assertIn("zhixu_locale", i18n)
        self.assertIn("navigator.language", i18n)
        self.assertIn("'Teacher Workspace'", i18n)

    def test_desktop_onboarding_persists_locale_and_shares_it_with_webview(self):
        source = (ROOT / "desktop/main.js").read_text(encoding="utf-8")
        self.assertIn("function createConsentWindow(locale = 'zh')", source)
        self.assertIn("zhixu-consent://locale", source)
        self.assertIn("locale: acceptedLocale || locale", source)
        self.assertIn("name: 'zhixu_locale'", source)
        self.assertIn("app.getLocale()", source)
        self.assertIn("Terms of Service", source)
        self.assertIn("Privacy Policy", source)

    def test_chrome_extension_has_localized_metadata_and_language_selector(self):
        root = ROOT / "chrome-extension/ai-grading-extension"
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["default_locale"], "zh_CN")
        self.assertEqual(manifest["name"], "__MSG_extName__")
        self.assertTrue((root / "_locales/en/messages.json").is_file())
        self.assertTrue((root / "_locales/zh_CN/messages.json").is_file())
        source = (root / "content.js").read_text(encoding="utf-8")
        self.assertIn('id="gradeLang"', source)
        self.assertIn("chrome.storage.local.set({ locale: extLocale }", source)
        self.assertIn("translatePanel()", source)

    def test_unified_login_uses_zhixu_brand_and_shared_theme_selector(self):
        login = (ROOT / "templates/login.html").read_text(encoding="utf-8")
        auth = (ROOT / "templates/auth_base.html").read_text(encoding="utf-8")
        self.assertIn("zhixu-logo.svg", login)
        self.assertIn("{{ APP_NAME }}", login)
        self.assertIn("统一登录", login)
        self.assertIn("登录知序 AI", login)
        self.assertNotIn("家长登录", login)
        self.assertNotIn("进入家长中心", login)
        self.assertNotIn("进入家庭答题", login)
        self.assertIn("zhixu_themes.css", auth)
        self.assertIn("zhixu_theme.js", auth)
        self.assertIn('id="zhixuLoginTheme"', auth)
        self.assertIn('localStorage.getItem("zhixu-theme")', auth)
        self.assertIn("window.zhixuSetTheme", auth)
        self.assertIn("智慧学习", login)
        self.assertIn("家校协同", login)
        self.assertIn("成长记录", login)

    def test_bilingual_dictionary_covers_core_role_workflows_and_page_titles(self):
        source = (ROOT / "static/zhixu_i18n.js").read_text(encoding="utf-8")
        required_phrases = [
            "Teacher Workspace · Zhixu AI",
            "学校管理中心 · 知序 AI",
            "学生学习空间 · 知序 AI",
            "家长中心 · 知序 AI",
            "系统管理中心 · 知序 AI",
            "创建考试", "成绩区间分布", "每周课表",
            "发布到学校班级", "保存评分", "AI 优化教案",
            "家长请假审批与记录", "学生考勤登记",
            "账号与权限中心", "数据备份", "安全审计日志",
            "首次登录，请修改初始密码", "验证并登录", "FAMILY QUIZ · 锁屏答题 · 每日打卡",
            "《用户协议》", "《隐私政策》", "爸爸妈妈登录", "保存新密码并进入学习空间",
        ]
        for phrase in required_phrases:
            with self.subTest(phrase=phrase):
                self.assertIn("'" + phrase + "'", source)
        self.assertIn("data-i18n-skip", source)
        self.assertIn("SameSite=Lax", source)
        self.assertIn("Max-Age=31536000", source)

    def test_desktop_onboarding_persists_theme_and_shares_it_with_webview(self):
        source = (ROOT / "desktop/main.js").read_text(encoding="utf-8")
        self.assertIn("function validTheme(value)", source)
        self.assertIn('id="theme"', source)
        self.assertIn("zhixu-consent://theme", source)
        self.assertIn("themeUpdatedAt: updatedAt", source)
        self.assertIn("name: 'zhixu_theme'", source)
        self.assertIn("name: 'zhixu_theme_updated'", source)
        self.assertIn("cookies.get({ url, name: 'zhixu_theme' })", source)
        self.assertIn("cookieUpdatedAt > configUpdatedAt", source)
        self.assertIn("expirationDate: themeCookieExpiry", source)
        self.assertIn("createMainWindow(url, locale, cfg.theme)", source)
        for mode in ("blue", "eye", "dark", "system"):
            with self.subTest(mode=mode):
                self.assertIn("'" + mode + "'", source)

    def test_web_theme_reads_desktop_cookie_and_persists_timestamped_preference(self):
        source = (ROOT / "static/zhixu_theme.js").read_text(encoding="utf-8")
        self.assertIn('var storageKey = "zhixu-theme"', source)
        self.assertIn('var cookieKey = "zhixu_theme"', source)
        self.assertIn('var updatedKey = "zhixu_theme_updated"', source)
        self.assertIn("function readCookie(key)", source)
        self.assertIn("var preference = readCookie(cookieKey)", source)
        self.assertIn("localStorage.getItem(storageKey)", source)
        self.assertIn("String(Date.now())", source)
        self.assertIn("window.zhixuSetTheme", source)

    def test_desktop_lockscreen_and_backend_contracts_have_no_silent_bugs(self):
        import re
        # 1. All /api/lockquiz/* endpoints called by desktop/src/*.js must exist in routes/lockquiz_device_routes.py
        route_src = (ROOT / "routes/lockquiz_device_routes.py").read_text(encoding="utf-8")
        defined_routes = set(re.findall(r"@app\.route\(\s*['\"]([^'\"]+)['\"]", route_src))
        main_src = (ROOT / "desktop/main.js").read_text(encoding="utf-8")
        handled_ipc = set(re.findall(r"u\.hostname\s*===\s*['\"]([a-zA-Z0-9_-]+)['\"]", main_src))
        for p in sorted((ROOT / "desktop/src").glob("*.js")):
            txt = p.read_text(encoding="utf-8")
            for ep in re.findall(r"['\"](/api/lockquiz/[a-zA-Z0-9_/-]+)", txt):
                self.assertIn(ep, defined_routes, f"{p.name} calls missing route {ep}")
            for act in re.findall(r"#__zx_lock=([a-zA-Z0-9_-]+)", txt):
                self.assertIn(act, handled_ipc, f"{p.name} emits unhandled IPC action {act}")
            if p.name in ("vkb.js", "face_v2.js", "parent_hub.js", "quiz_engine.js"):
                self.assertNotIn("${", txt, f"{p.name} contains unexpanded template interpolation")
                self.assertNotIn("\\\\'", txt, f"{p.name} contains broken double-escaped quote")
        # 1b. lockscreen_tpl.js is a JS template literal: a raw backslash-quote inside its <script> gets unescaped by Node into a SyntaxError!
        tpl_txt = (ROOT / "desktop/src/lockscreen_tpl.js").read_text(encoding="utf-8")
        tpl_sm = re.search(r"<script>(.*)</script>", tpl_txt, re.S)
        self.assertIsNotNone(tpl_sm)
        self.assertNotIn("\\'", tpl_sm.group(1), "lockscreen_tpl.js <script> must not contain \\' inside template literal (use data-* attributes)")
        # 2. All LqPointLog(...) calls in routes/*.py must use valid columns only
        valid_cols = {"owner_id", "kid_id", "delta", "balance", "kind", "note", "ref_id", "created_at", "created_by_id"}
        for rp in sorted((ROOT / "routes").glob("*.py")):
            rtxt = rp.read_text(encoding="utf-8")
            for m in re.finditer(r"LqPointLog\(([^)]+)\)", rtxt, re.S):
                kw = set(re.findall(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\s*=", m.group(1)))
                self.assertEqual(set(), kw - valid_cols, f"Invalid LqPointLog kwargs in {rp.name}: {kw - valid_cols}")


if __name__ == "__main__":
    unittest.main()
