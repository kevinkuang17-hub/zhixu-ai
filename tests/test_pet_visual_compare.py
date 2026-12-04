import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tools.pet_visual_compare import compare_images


class PetVisualCompareTests(unittest.TestCase):
    def test_identical_images_have_zero_difference(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reference = root / "reference.png"
            target = root / "target.png"
            output = root / "comparison.png"
            Image.new("RGB", (32, 24), (220, 180, 140)).save(reference)
            Image.new("RGB", (32, 24), (220, 180, 140)).save(target)

            result = compare_images(reference, target, output)

            self.assertEqual(0, result["changed_pixel_count"])
            self.assertEqual(0, result["mean_absolute_error_rgb"])
            self.assertTrue(output.exists())
            with Image.open(output) as comparison:
                self.assertEqual((96, 24), comparison.size)

    def test_different_pixels_are_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reference = root / "reference.png"
            target = root / "target.png"
            output = root / "comparison.png"
            Image.new("RGB", (10, 10), (0, 0, 0)).save(reference)
            Image.new("RGB", (10, 10), (255, 255, 255)).save(target)

            result = compare_images(reference, target, output)

            self.assertEqual(100, result["changed_pixel_count"])
            self.assertEqual(1, result["changed_pixel_ratio"])
            self.assertGreater(result["mean_absolute_error_rgb"], 0)

    def test_viewport_mismatch_is_rejected_without_resizing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reference = root / "reference.png"
            target = root / "target.png"
            Image.new("RGB", (10, 10)).save(reference)
            Image.new("RGB", (11, 10)).save(target)

            with self.assertRaisesRegex(ValueError, "viewport mismatch"):
                compare_images(reference, target, root / "comparison.png")

    def test_threshold_is_validated(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reference = root / "reference.png"
            target = root / "target.png"
            Image.new("RGB", (2, 2)).save(reference)
            Image.new("RGB", (2, 2)).save(target)

            with self.assertRaisesRegex(ValueError, "threshold"):
                compare_images(reference, target, root / "comparison.png", 256)


if __name__ == "__main__":
    unittest.main()
