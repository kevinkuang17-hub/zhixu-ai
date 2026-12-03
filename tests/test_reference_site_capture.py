import unittest
from tools.reference_site_capture import allowed_url, normalize_url, origin, redact_metadata


class ReferenceCapturePolicyTests(unittest.TestCase):
    def test_only_http_https_absolute_urls(self):
        self.assertEqual(normalize_url("https://example.com/a#section"), "https://example.com/a")
        for value in ("file:///etc/passwd", "javascript:alert(1)", "https://user:pass@example.com"):
            with self.assertRaises(ValueError):
                normalize_url(value)

    def test_origin_and_path_allowlist(self):
        allowed = {origin("https://example.com")}
        self.assertTrue(allowed_url("https://example.com/pets/list", allowed, ("/pets",)))
        self.assertFalse(allowed_url("https://evil.example/pets", allowed, ("/pets",)))
        self.assertFalse(allowed_url("https://example.com/admin", allowed, ("/pets",)))
        self.assertFalse(allowed_url("https://example.com.evil.test/pets", allowed, ("/pets",)))

    def test_sensitive_fields_are_removed(self):
        source = {"title": "Pet Center", "session_token": "secret", "controls": [{"label": "Search"}],
                  "student_name": "private"}
        cleaned = redact_metadata(source)
        self.assertEqual(cleaned, {"title": "Pet Center", "controls": [{"label": "Search"}]})


if __name__ == "__main__":
    unittest.main()
