import tempfile
import unittest
from pathlib import Path

from nudge_launcher.config import (
    ApiProvider,
    HarnessDefinition,
    ModelEntry,
    config_from_dict,
    default_config,
    load_config,
    remove_api_provider,
    remove_harness,
    save_config,
    upsert_api_provider,
    upsert_harness,
    upsert_model,
)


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

    def test_upsert_api_provider_replaces_existing(self):
        cfg = default_config()
        upsert_api_provider(cfg, ApiProvider(id="local", name="Local", base_url="http://127.0.0.1:8000/v1"))
        upsert_api_provider(cfg, ApiProvider(id="local", name="Local 2", base_url="http://127.0.0.1:8891/v1"))
        providers = [p for p in cfg.api_providers if p.id == "local"]
        self.assertEqual(len(providers), 1)
        self.assertEqual(providers[0].base_url, "http://127.0.0.1:8891/v1")

    def test_remove_harness_updates_default(self):
        cfg = default_config()
        upsert_harness(
            cfg,
            HarnessDefinition(
                id="custom",
                name="Custom",
                label="Cstm",
                command_template='custom --model "{model_id}" {extra_args}',
                known=False,
            ),
        )
        cfg.settings.default_harness_id = "custom"
        self.assertTrue(remove_harness(cfg, "custom"))
        self.assertNotEqual(cfg.settings.default_harness_id, "custom")

    def test_remove_api_provider_reports_missing(self):
        cfg = default_config()
        self.assertFalse(remove_api_provider(cfg, "missing"))


if __name__ == "__main__":
    unittest.main()
