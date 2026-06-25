import unittest

from nudge_launcher.config import HarnessDefinition, ModelEntry, default_config
from nudge_launcher.discovery import normalize_endpoint
from nudge_launcher.renderer import render_batch


class DiscoveryRendererTests(unittest.TestCase):
    def test_normalize_endpoint_strips_v1(self):
        self.assertEqual("http://127.0.0.1:8000", normalize_endpoint("127.0.0.1:8000/v1"))

    def test_render_includes_watchdog_when_enabled(self):
        cfg = default_config()
        model = ModelEntry(id="m", name="M", model_id="model", endpoint="http://127.0.0.1:8000")
        harness = next(h for h in cfg.harnesses if h.id == "pi")
        text = render_batch(cfg, model, harness)
        self.assertIn("start_watchdog_elevated.ps1", text)
        self.assertIn("nudge: on", text)

    def test_render_omits_watchdog_when_model_disabled(self):
        cfg = default_config()
        model = ModelEntry(id="m", name="M", model_id="model", endpoint="http://127.0.0.1:8000")
        model.nudge.enabled = False
        harness = next(h for h in cfg.harnesses if h.id == "pi")
        text = render_batch(cfg, model, harness)
        self.assertNotIn("start-v2-watchdog-elevated.ps1", text)
        self.assertIn("nudge: off", text)

    def test_custom_harness_can_use_template(self):
        cfg = default_config()
        model = ModelEntry(id="m", name="M", model_id="model", endpoint="http://127.0.0.1:8000")
        harness = HarnessDefinition(
            id="custom",
            name="Custom",
            label="Cus",
            command_template='custom-agent --url "{endpoint}" --model "{model_id}" {extra_args}',
            supports_nudge=False,
            known=False,
        )
        text = render_batch(cfg, model, harness)
        self.assertIn('custom-agent --url "http://127.0.0.1:8000/v1"', text)

    def test_render_does_not_double_append_v1(self):
        cfg = default_config()
        model = ModelEntry(id="m", name="M", model_id="model", endpoint="http://127.0.0.1:8000/v1")
        harness = next(h for h in cfg.harnesses if h.id == "pi")
        text = render_batch(cfg, model, harness)
        self.assertIn("set OPENAI_BASE_URL=http://127.0.0.1:8000/v1", text)
        self.assertNotIn("/v1/v1", text)


if __name__ == "__main__":
    unittest.main()
