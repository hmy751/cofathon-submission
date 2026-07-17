#!/usr/bin/env python3
"""Recover or refresh this repository's Codex conversation logs."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys


SCRIPT_DIR = Path(__file__).resolve().parent
SAVE_LOG = SCRIPT_DIR / "save_log.py"


def _metadata(path: Path) -> tuple[Path, str] | None:
    """Read the first session_meta row without loading conversation content."""
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            for line in handle:
                try:
                    obj = json.loads(line)
                except (TypeError, ValueError):
                    continue
                if not isinstance(obj, dict) or obj.get("type") != "session_meta":
                    continue
                payload = obj.get("payload")
                if not isinstance(payload, dict) or not payload.get("cwd"):
                    return None
                session_id = str(payload.get("id") or _id_from_filename(path))
                return Path(str(payload["cwd"])).expanduser().resolve(), session_id
    except OSError:
        return None
    return None


def _id_from_filename(path: Path) -> str:
    return re.sub(
        r"^rollout-\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}-",
        "",
        path.stem,
    )


def _belongs_to_repo(session_cwd: Path, root: Path) -> bool:
    return session_cwd == root or root in session_cwd.parents


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=SCRIPT_DIR.parent)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    root = args.root.expanduser().resolve()
    codex_home = Path(
        os.environ.get("CODEX_HOME") or (Path.home() / ".codex")
    ).expanduser()
    sessions = codex_home / "sessions"
    if not sessions.is_dir():
        print(f"Codex 세션 폴더가 없습니다: {sessions}", file=sys.stderr)
        return 1

    matched = 0
    for rollout in sorted(sessions.rglob("rollout-*.jsonl")):
        metadata = _metadata(rollout)
        if metadata is None:
            continue
        session_cwd, session_id = metadata
        if not _belongs_to_repo(session_cwd, root):
            continue

        matched += 1
        if args.dry_run:
            print(f"확인: {session_id} ({session_cwd})")
            continue

        payload = json.dumps(
            {
                "transcript_path": str(rollout),
                "cwd": str(root),
                "session_id": session_id,
            },
            ensure_ascii=False,
        )
        completed = subprocess.run(
            [sys.executable, str(SAVE_LOG), "--tool", "codex", "--strict"],
            input=payload,
            text=True,
            check=False,
        )
        if completed.returncode == 0:
            print(f"갱신: {session_id}")
        else:
            print(f"실패: {session_id}", file=sys.stderr)

    if matched == 0:
        print(f"이 저장소에서 시작한 Codex 세션을 찾지 못했습니다: {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
