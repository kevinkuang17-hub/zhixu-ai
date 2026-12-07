"""Regression tests for whole-site asset inventory aggregation."""
import unittest

from tools.reference_site_capture import _build_asset_inventory


class WebsiteCaptureAssetInventoryTests(unittest.TestCase):
    def test_deduplicates_assets_shared_between_pages(self):
        records = [
            {
                "access_status": "captured",
                "asset_metadata": [
                    {"url": "https://cdn.example.test/pet.png", "asset_type": "image", "width": 320, "height": 240},
                    {"url": "https://cdn.example.test/app.woff2", "asset_type": "font"},
                ],
            },
            {
                "access_status": "captured",
                "asset_metadata": [
                    {"url": "https://cdn.example.test/pet.png", "asset_type": "image"},
                    {"url": "https://cdn.example.test/shop.png", "asset_type": "image"},
                ],
            },
            {
                "access_status": "capture_incomplete",
                "asset_metadata": [
                    {"url": "https://cdn.example.test/shop.png", "asset_type": "image"},
                ],
            },
            {
                "access_status": "capture_failed",
                "asset_metadata": [
                    {"url": "https://cdn.example.test/ignored.png", "asset_type": "image"},
                ],
            },
        ]

        inventory, summary = _build_asset_inventory(records)

        self.assertEqual(3, summary["unique_asset_count"])
        self.assertEqual(5, summary["total_references"])
        self.assertEqual(2, summary["duplicate_reference_count"])
        self.assertEqual(2, inventory["image"]["count"])
        self.assertEqual(1, inventory["font"]["count"])
        self.assertEqual(
            {"https://cdn.example.test/pet.png", "https://cdn.example.test/shop.png"},
            {item["url"] for item in inventory["image"]["examples"]},
        )

    def test_ignores_assets_without_url_and_malformed_records(self):
        inventory, summary = _build_asset_inventory([
            {"access_status": "captured", "asset_metadata": [{"asset_type": "image"}]},
            {"access_status": "captured", "asset_metadata": ["not-an-object"]},
            {"access_status": "capture_failed", "asset_metadata": [
                {"url": "https://cdn.example.test/failed.png", "asset_type": "image"}
            ]},
        ])
        self.assertEqual({}, inventory)
        self.assertEqual(0, summary["unique_asset_count"])
        self.assertEqual(0, summary["total_references"])


if __name__ == "__main__":
    unittest.main()
