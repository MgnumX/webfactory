import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from preflight import (
    fallbacks_for,
    parse_skill_metadata,
    probe_tool,
    relevant_skill_summary,
    scan_skill_dirs,
)


class PreflightTests(unittest.TestCase):
    def test_parses_skill_name_and_declared_version(self):
        metadata = parse_skill_metadata(
            "---\nname: impeccable\nversion: 2.1.0\ndescription: test\n---\n"
        )
        self.assertEqual(metadata, {"name": "impeccable", "version": "2.1.0"})

    def test_scans_only_skill_manifests_and_reports_unknown_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            versioned = root / "one" / "SKILL.md"
            unversioned = root / "two" / "SKILL.md"
            versioned.parent.mkdir()
            unversioned.parent.mkdir()
            versioned.write_text("---\nname: rea\nversion: 1.4.0\n---\n")
            unversioned.write_text("---\nname: impeccable\n---\n")

            found = scan_skill_dirs([root, root])

        self.assertEqual(
            [(skill["name"], skill["version"]) for skill in found],
            [("impeccable", "not declared"), ("rea", "1.4.0")],
        )

    def test_missing_tool_is_reported_without_running_a_command(self):
        with patch("preflight.shutil.which", return_value=None), patch(
            "preflight.subprocess.run"
        ) as run:
            result = probe_tool("lighthouse")
        self.assertFalse(result["available"])
        run.assert_not_called()

    def test_optional_tools_and_skills_get_explicit_fallbacks(self):
        fallbacks = fallbacks_for(
            {
                "playwright": True,
                "google-chrome": True,
                "axe": False,
                "lighthouse": False,
            },
            ["impeccable"],
        )
        ids = {item["capability"] for item in fallbacks}
        self.assertIn("accessibility", ids)
        self.assertIn("performance", ids)
        self.assertIn("benchmarking", ids)
        self.assertNotIn("browser_qa", ids)

    def test_text_summary_groups_relevant_copies_only(self):
        skills = [
            {"name": "impeccable", "version": "4.10", "sha256": "a", "path": "/a"},
            {"name": "impeccable", "version": "4.10", "sha256": "b", "path": "/b"},
            {"name": "unrelated", "version": "1", "sha256": "c", "path": "/c"},
        ]
        summary = relevant_skill_summary(skills)
        self.assertEqual(len(summary), 1)
        self.assertEqual(summary[0]["manifests"], 2)
        self.assertEqual(len(summary[0]["fingerprints"]), 2)

    def test_unknown_tool_name_is_rejected(self):
        with self.assertRaises(ValueError):
            probe_tool("some-arbitrary-command")


if __name__ == "__main__":
    unittest.main()
