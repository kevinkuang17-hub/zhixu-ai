"""Regression tests for unique asset-to-component association coverage."""
import unittest

from tools.reference_site_capture import _asset_component_summary


class WebsiteCaptureAssetComponentSummaryTests(unittest.TestCase):
    def test_unique_assets_and_component_links_are_deduplicated(self):
        shared = "https://cdn.example.test/pet.png"
        records = [
            {
                "source_url": "https://example.test/pets",
                "access_status": "captured",
                "asset_metadata": [
                    {
                        "url": shared,
                        "asset_type": "image",
                        "component_refs": [{
                            "component_id": "pet-card",
                            "component_label": "Pet card",
                            "reference_count": 2,
                        }],
                    },
                    {
                        "url": shared,
                        "asset_type": "image",
                        "component_refs": [{
                            "component_id": "pet-card",
                            "component_label": "Pet card",
                            "reference_count": 2,
                        }],
                    },
                    {
                        "url": "https://cdn.example.test/banner.png",
                        "asset_type": "image",
                        "component_refs": [],
                    },
                ],
            },
            {
                "source_url": "https://example.test/community",
                "access_status": "capture_incomplete",
                "asset_metadata": [
                    {
                        "url": shared,
                        "asset_type": "image",
                        "component_refs": [],
                    },
                    {
                        "url": "https://cdn.example.test/community.png",
                        "asset_type": "image",
                        "component_refs": [{
                            "component_id": "community-feed",
                            "component_label": "Community feed",
                        }],
                    },
                ],
            },
            {
                "source_url": "https://example.test/failed",
                "access_status": "capture_failed",
                "asset_metadata": [{
                    "url": "https://cdn.example.test/ignored.png",
                    "asset_type": "image",
                    "component_refs": [],
                }],
            },
        ]

        summary = _asset_component_summary(records)

        self.assertEqual(3, summary["unique_asset_count"])
        self.assertEqual(2, summary["associated_unique_asset_count"])
        self.assertEqual(1, summary["unassociated_unique_asset_count"])
        self.assertAlmostEqual(2 / 3, summary["unique_association_rate"])
        self.assertEqual(5, summary["asset_reference_count"])
        self.assertEqual(5, summary["asset_count"])
        self.assertEqual(2, summary["unassociated_asset_count"])
        pet_card = next(item for item in summary["components"] if item["component_id"] == "pet-card")
        self.assertEqual(1, pet_card["asset_count"])
        self.assertEqual(2, pet_card["reference_count"])

    def test_url_less_assets_are_reported_but_not_claimed_as_unique(self):
        summary = _asset_component_summary([
            {
                "source_url": "https://example.test",
                "access_status": "captured",
                "asset_metadata": [
                    {"asset_type": "image", "component_refs": []},
                    {"url": "", "asset_type": "font", "component_refs": []},
                ],
            }
        ])
        self.assertEqual(0, summary["unique_asset_count"])
        self.assertEqual(2, summary["assets_without_url_count"])
        self.assertEqual(0, summary["unique_association_rate"])


if __name__ == "__main__":
    unittest.main()
