import tempfile
import unittest
from pathlib import Path

from nudge_launcher.harness_discovery import find_harness_candidates, harness_from_executable


class HarnessDiscoveryTests(unittest.TestCase):
    def test_find_known_harness_in_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "pi.cmd"
            exe.write_text("@echo off\n", encoding="utf-8")
            candidates = find_harness_candidates(tmp)
        self.assertEqual(candidates[0].harness_id, "pi")

    def test_custom_harness_from_executable(self):
        harness = harness_from_executable("My Agent", "C:/Tools/my-agent.cmd")
        self.assertEqual(harness.id, "my-agent")
        self.assertIn("--model", harness.command_template)


if __name__ == "__main__":
    unittest.main()

