import time
import unittest
from pathlib import Path

from nudge_launcher.watchdog.classifier import Decision, classify
from nudge_launcher.watchdog.cli import _nudge_text_for_decision
from nudge_launcher.watchdog.events import Event, SessionRef


class WatchdogClassifierTests(unittest.TestCase):
    def test_context_limit_400_allows_targeted_recovery_nudge(self):
        session = SessionRef("pi", "qwen", Path("session.jsonl"), time.time() - 60)
        event = Event(
            harness="pi",
            profile="qwen",
            session_path=session.path,
            event_id="e1",
            timestamp="2026-06-25T20:01:00Z",
            role="assistant",
            stop_reason="error",
            text=(
                "Upstream HTTP error: {'error': {'message': \"This model's maximum context length is "
                "131072 tokens. However, you requested 32768 output tokens and your prompt contains "
                "at least 98305 input tokens, for a total of at least 131073 tokens. Please reduce "
                "the length of the input prompt or the number of requested output tokens. "
                "(parameter=input_tokens, value=98305)\", 'type': 'BadRequestError', 'code': 400}}"
            ),
        )
        decision = classify([event], session, now=time.time())
        self.assertEqual("context_or_compaction_failure", decision.kind)
        self.assertTrue(decision.allow_nudge)

    def test_context_recovery_nudge_mentions_reducing_output(self):
        text = _nudge_text_for_decision(Decision("context_or_compaction_failure", True, "test"), "continue")
        self.assertIn("context/output-token limit", text)
        self.assertIn("reducing requested output", text)
        self.assertIn("summarizing or compacting", text)


if __name__ == "__main__":
    unittest.main()
