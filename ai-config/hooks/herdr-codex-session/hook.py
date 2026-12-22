#!/usr/bin/env python3
"""Codex のセッションを、そのセッションを表示しているペインのものとして Herdr に報告する。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from herdr_pane import codex_pane

REPORT_TIMEOUT_SECONDS = 5


def report_script() -> Path:
    return Path.home() / ".codex" / "herdr-agent-state.sh"


def report_session(raw_event: str) -> None:
    if os.environ.get("HERDR_ENV") != "1":
        return
    event = json.loads(raw_event)
    session_id = event.get("session_id") if isinstance(event, dict) else None
    if not isinstance(session_id, str) or not session_id:
        return
    script = report_script()
    if not script.is_file():
        return
    pane = codex_pane(session_id)
    if pane is None:
        return

    # herdr-agent-state.sh を直接編集しないのは、Herdr の連携更新で上書きされるため。
    subprocess.run(
        ["sh", str(script), "session"],
        input=raw_event,
        text=True,
        capture_output=True,
        timeout=REPORT_TIMEOUT_SECONDS,
        env={**os.environ, "HERDR_PANE_ID": pane["pane_id"]},
        check=False,
    )


def main() -> int:
    try:
        report_session(sys.stdin.read())
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
