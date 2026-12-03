import unittest

from zhixu_website_intelligence import (
    normalize_capture_url,
    normalize_origin,
    normalize_path_prefixes,
    path_is_allowed,
    validate_job_limits,
)


class WebsiteIntelligenceValidationTests(unittest.TestCase):
    def test_origin_requires_public_https_origin_only(self):
        self.assertEqual(normalize_origin("https://otf-pub-cdn.ourteacher.cc/"),
                         "https://otf-pub-cdn.ourteacher.cc")
        for value in (
            "http://example.com", "https://example.com/path",
            "https://example.com?token=x", "https://user:pass@example.com",
            "https://localhost", "https://127.0.0.1", "https://192.168.1.10",
            "https://example.local", "https://example.com:8443", "https://8.8.8.8", "https://bad..host.com", "https://-bad.example.com",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_origin(value)

    def test_path_prefixes_reject_traversal_and_normalize_duplicates(self):
        self.assertEqual(normalize_path_prefixes(["/pet/", "/archive", "/pet"]), ("/pet", "/archive"))
        self.assertTrue(path_is_allowed("/pet/archive", ("/pet",)))
        self.assertFalse(path_is_allowed("/pets", ("/pet",)))
        for value in ([], ["pet"], ["/pet/../admin"], ["/pet/12345"], ["/pet?x=1"], ["/pet#x"], ["/pet\\admin"]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_path_prefixes(value)

    def test_start_url_is_same_origin_and_inside_allowlisted_path(self):
        url = normalize_capture_url(
            "https://example.com/pet/archive?tab=history&session_token=secret&student_id=123&user=alice#top",
            "https://example.com", ("/pet",)
        )
        self.assertEqual(url, "https://example.com/pet/archive?tab=history")
        for value in (
            "https://evil.example/pet", "http://example.com/pet",
            "https://example.com/admin", "https://example.com/pet/../admin", "https://example.com/student/12345/pet",
            "https://user@example.com/pet",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_capture_url(value, "https://example.com", ("/pet",))

    def test_job_limits_are_bounded(self):
        self.assertEqual(validate_job_limits("30", "2"), (30, 2))
        for pages, depth in ((0, 1), (101, 1), (10, -1), (10, 6), ("bad", 1)):
            with self.subTest(pages=pages, depth=depth), self.assertRaises(ValueError):
                validate_job_limits(pages, depth)


if __name__ == "__main__":
    unittest.main()
