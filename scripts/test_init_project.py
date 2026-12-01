import tempfile
import unittest
from pathlib import Path
from init_project import seed


class SeedTests(unittest.TestCase):
    def test_fresh_and_repeat(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "project"
            created, skipped = seed(root)
            self.assertEqual(len(created), 12)
            self.assertFalse(skipped)
            self.assertTrue((root / ".webfactory/BRIEF.md").is_file())
            self.assertTrue((root / ".webfactory/.gitignore").is_file())
            self.assertTrue((root / ".webfactory/STATE.json").is_file())
            self.assertTrue((root / "PRODUCT.md").is_file())
            again, preserved = seed(root)
            self.assertFalse(again)
            self.assertEqual(set(created), set(preserved))

    def test_preserve_existing(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            f = root / "DESIGN.md"
            f.write_text("client design", encoding="utf-8")
            _, skipped = seed(root)
            self.assertIn("DESIGN.md", skipped)
            self.assertEqual(f.read_text(), "client design")

    def test_reject_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            root = base / "project"
            outside = base / "outside"
            root.mkdir()
            outside.mkdir()
            (root / ".webfactory").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                seed(root)
            self.assertFalse(list(outside.iterdir()))

    def test_reject_directory_in_place_of_file(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "DESIGN.md").mkdir()
            with self.assertRaises(ValueError):
                seed(root)


if __name__ == "__main__":
    unittest.main()
