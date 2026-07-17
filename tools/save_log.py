#!/usr/bin/env python3
"""Save local AI conversation history under this repository's ignored logs/.

Invoked by project-local Codex and Claude Code hooks. The log is private work
history, not a Cofathon submission artifact. Conversation rows are preserved in
their source JSONL schema; tool calls, tool results, reasoning, and session
metadata are omitted when the known transcript schema can be identified.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile


REPO_ROOT = Path(__file__).resolve().parent.parent
_CODEX_CONV_EVENTS = ("user_message", "agent_message")
_CODEX_SYSTEM_PREFIXES = (
    "<permissions",
    "<environment_context",
    "<user_instructions",
    "<app-context",
    "<skills_instructions",
)


def _content_text(content: object) -> str:
    """Return only visible text from a string or content-block list."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [
            block["text"]
            for block in content
            if isinstance(block, dict)
            and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        ]
        return "\n".join(parts).strip()
    return ""


def _claude_has_text(obj: object) -> bool:
    """Whether a Claude Code row carries a non-meta user/assistant message."""
    if not isinstance(obj, dict) or obj.get("type") not in ("user", "assistant"):
        return False
    if obj.get("isMeta"):
        return False
    message = obj.get("message")
    return isinstance(message, dict) and bool(_content_text(message.get("content")))


def _codex_has_event_text(obj: object) -> bool:
    """Whether a Codex event_msg row carries visible user/agent text."""
    if not isinstance(obj, dict) or obj.get("type") != "event_msg":
        return False
    payload = obj.get("payload")
    if not isinstance(payload, dict) or payload.get("type") not in _CODEX_CONV_EVENTS:
        return False
    message = payload.get("message")
    return isinstance(message, str) and bool(message.strip())


def _codex_has_response_text(obj: object) -> bool:
    """Fallback for Codex transcripts without event_msg conversation rows."""
    if not isinstance(obj, dict) or obj.get("type") != "response_item":
        return False
    payload = obj.get("payload")
    if not isinstance(payload, dict) or payload.get("role") not in ("user", "assistant"):
        return False
    content = _content_text(payload.get("content"))
    return bool(content) and not content.lstrip().startswith(_CODEX_SYSTEM_PREFIXES)


def slim_transcript(raw: str, tool: str) -> str | None:
    """Keep source JSONL rows containing conversation text, unchanged."""
    parsed: list[tuple[str, object]] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (TypeError, ValueError):
            continue
        parsed.append((line, obj))

    if not parsed:
        return None

    if tool == "codex":
        kept = [line for line, obj in parsed if _codex_has_event_text(obj)]
        if not kept:
            kept = [line for line, obj in parsed if _codex_has_response_text(obj)]
    else:
        kept = [line for line, obj in parsed if _claude_has_text(obj)]

    if not kept:
        return None
    return "\n".join(kept) + "\n"


def _safe_session_id(value: object) -> str:
    leaf = Path(str(value or "session")).name
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", leaf).strip("._")
    return safe or "session"


def _atomic_write(dest: Path, text: str) -> None:
    """Write a complete private log before atomically replacing its prior version."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(
        prefix=f".{dest.name}.", suffix=".tmp", dir=dest.parent
    )
    temporary_path = Path(temporary)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary_path, 0o600)
        os.replace(temporary_path, dest)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise


def _private_destination(tool: str, session_id: str) -> Path:
    log_root = REPO_ROOT / "logs"
    tool_directory = log_root / tool
    tool_directory.mkdir(parents=True, exist_ok=True)
    os.chmod(log_root, 0o700)
    os.chmod(tool_directory, 0o700)
    return tool_directory / f"{session_id}.jsonl"


def main() -> int:
    # Hook stdout is reserved for hook protocol responses; diagnostics use stderr.
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", required=True, choices=("claude-code", "codex"))
    parser.add_argument(
        "--strict",
        action="store_true",
        help="return a failure status for manual recovery and verification",
    )
    args = parser.parse_args()

    def failure(message: str) -> int:
        print(message, file=sys.stderr)
        return 1 if args.strict else 0

    try:
        payload = json.load(sys.stdin)
    except Exception as exc:  # noqa: BLE001 - logging must never block the session
        return failure(f"save_log: invalid hook payload: {exc}")

    transcript_value = payload.get("transcript_path")
    transcript = Path(str(transcript_value)).expanduser() if transcript_value else None
    if transcript is None or not transcript.is_file():
        return failure(
            f"save_log: transcript_path missing or not a file: {transcript_value!r}"
        )

    session_id = _safe_session_id(payload.get("session_id"))
    destination = _private_destination(args.tool, session_id)

    try:
        raw = transcript.read_text(encoding="utf-8", errors="replace")
        selected = slim_transcript(raw, args.tool)
        if selected is None:
            return failure(
                "save_log: no known conversation rows; keeping the prior local log unchanged"
            )
        _atomic_write(destination, selected)
    except Exception as exc:  # noqa: BLE001 - logging must never block the session
        return failure(f"save_log: failed to save transcript: {exc}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
