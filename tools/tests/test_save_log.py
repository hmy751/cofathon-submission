import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


MODULE_PATH = Path(__file__).resolve().parents[1] / "save_log.py"
SPEC = importlib.util.spec_from_file_location("cofathon_save_log", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
save_log = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(save_log)


def row(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False)


class SlimTranscriptTests(unittest.TestCase):
    def test_codex_keeps_only_conversation_events(self) -> None:
        user = {"type": "event_msg", "payload": {"type": "user_message", "message": "질문"}}
        tool = {"type": "response_item", "payload": {"type": "function_call", "name": "tool"}}
        agent = {"type": "event_msg", "payload": {"type": "agent_message", "message": "답변"}}
        raw = "\n".join((row(user), row(tool), row(agent))) + "\n"

        self.assertEqual(save_log.slim_transcript(raw, "codex"), f"{row(user)}\n{row(agent)}\n")

    def test_codex_uses_response_item_fallback_without_events(self) -> None:
        system = {
            "type": "response_item",
            "payload": {"role": "user", "content": "<environment_context>숨김</environment_context>"},
        }
        user = {"type": "response_item", "payload": {"role": "user", "content": "질문"}}
        assistant = {
            "type": "response_item",
            "payload": {"role": "assistant", "content": [{"type": "text", "text": "답변"}]},
        }
        raw = "\n".join((row(system), row(user), row(assistant))) + "\n"

        self.assertEqual(
            save_log.slim_transcript(raw, "codex"),
            f"{row(user)}\n{row(assistant)}\n",
        )

    def test_claude_ignores_meta_and_tool_only_rows(self) -> None:
        meta = {
            "type": "user",
            "isMeta": True,
            "message": {"content": "local command output"},
        }
        user = {"type": "user", "message": {"content": [{"type": "text", "text": "질문"}]}}
        tool_only = {
            "type": "assistant",
            "message": {"content": [{"type": "tool_use", "name": "tool"}]},
        }
        assistant = {"type": "assistant", "message": {"content": "답변"}}
        raw = "\n".join((row(meta), row(user), row(tool_only), row(assistant))) + "\n"

        self.assertEqual(
            save_log.slim_transcript(raw, "claude-code"),
            f"{row(user)}\n{row(assistant)}\n",
        )

    def test_unknown_schema_does_not_become_a_conversation_log(self) -> None:
        raw = row({"type": "session_meta", "payload": {"cwd": "/tmp"}}) + "\n"
        self.assertIsNone(save_log.slim_transcript(raw, "codex"))


class FileSafetyTests(unittest.TestCase):
    def test_atomic_write_replaces_complete_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "session.jsonl"
            save_log._atomic_write(destination, "first\n")
            save_log._atomic_write(destination, "second\n")

            self.assertEqual(destination.read_text(encoding="utf-8"), "second\n")
            self.assertEqual(destination.stat().st_mode & 0o777, 0o600)
            self.assertEqual(list(destination.parent.glob("*.tmp")), [])

    def test_session_id_is_filename_safe(self) -> None:
        self.assertEqual(save_log._safe_session_id("../../a b"), "a_b")


if __name__ == "__main__":
    unittest.main()
