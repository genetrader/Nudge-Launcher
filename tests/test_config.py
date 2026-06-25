import tempfile
import unittest
from pathlib import Path

from nudge_launcher.config import ModelEntry, config_from_dict, default_config, load_config, save_config, upsert_model


class ConfigTests(unittest.TestCase):
    def test_default_config_has_known_harnesses(self):
        cfg = default_config()
        ids = {h.id for h in cfg.harnesses}
        self.assertIn("pi", ids)
        self.assertIn("omp", ids)
        self.assertIn("openclaude", ids)

    def test_model_nudge_defaults_enabled(self):
        model = ModelEntry(id="m", name="M", model_id="m", endpoint="http://127.0.0.1:8000")
        self.assertTrue(model.nudge.enabled)
        self.assertTrue(model.nudge.loop_guard)

    def test_round_trip_config(self):
        cfg = default_config()
        upsert_model(cfg, ModelEntry(id="m", name="M", model_id="m", endpoint="http://127.0.0.1:8000"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            save_config(cfg, path)
            loaded = load_config(path)
        self.assertEqual(loaded.models[0].id, "m")
        self.assertEqual(loaded.harnesses[0].id, "pi")

    def test_load_legacy_shape_without_harnesses(self):
        cfg = config_from_dict({"models": []})
        self.assertTrue(cfg.harnesses)


if __name__ == "__main__":
    unittest.main()

