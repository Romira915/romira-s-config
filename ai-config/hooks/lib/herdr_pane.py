"""Hook を起動したエージェントが表示されている Herdr のペインを特定する。"""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from typing import Any, Optional

PANE_TITLE_TIMEOUT_SECONDS = 2
PANE_TITLE_POLL_SECONDS = 0.2
CODEX_TITLE_SESSION_ID_LENGTH = 29


def run_command(
    arguments: list[str],
    *,
    input_text: Optional[str] = None,
    timeout: int,
    cwd: Optional[str] = None,
    env: Optional[dict[str, str]] = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        arguments,
        input=input_text,
        text=True,
        capture_output=True,
        timeout=timeout,
        cwd=cwd,
        env=env,
        shell=False,
        check=False,
    )


def current_pane() -> Optional[dict[str, Any]]:
    executable = shutil.which("herdr")
    if executable is None:
        return None

    try:
        result = run_command(
            [executable, "pane", "current", "--current"],
            timeout=5,
        )
        payload = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, UnicodeDecodeError):
        return None

    if result.returncode != 0 or not isinstance(payload, dict):
        return None
    result_payload = payload.get("result")
    if not isinstance(result_payload, dict):
        return None
    pane = result_payload.get("pane")
    return pane if is_identified_pane(pane) else None


def is_identified_pane(pane: object) -> bool:
    return isinstance(pane, dict) and all(
        isinstance(pane.get(field), str) and pane[field]
        for field in ("pane_id", "tab_id", "workspace_id")
    )


def pane_list() -> Optional[list[dict[str, Any]]]:
    executable = shutil.which("herdr")
    if executable is None:
        return None

    try:
        result = run_command(
            [executable, "pane", "list"],
            timeout=5,
        )
        payload = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, UnicodeDecodeError):
        return None

    if result.returncode != 0 or not isinstance(payload, dict):
        return None
    result_payload = payload.get("result")
    if not isinstance(result_payload, dict):
        return None
    panes = result_payload.get("panes")
    if not isinstance(panes, list):
        return None
    return [pane for pane in panes if is_identified_pane(pane)]


def codex_pane(session_id: str) -> Optional[dict[str, Any]]:
    # HERDR_PANE_ID や Herdr の agent_session は使わない。Codex の Hook は全ペイン共有の
    # app-server daemon で動き、どちらも daemon を起動したペインを指すため。
    # https://github.com/openai/codex/issues/64518
    # ID 全体で照合しないのは、Codex が端末タイトルの ID を先頭29文字と "..." に省略するため。
    shown_id = session_id[:CODEX_TITLE_SESSION_ID_LENGTH]
    deadline = time.monotonic() + PANE_TITLE_TIMEOUT_SECONDS
    while True:
        panes = pane_list()
        if panes is None:
            return None
        matches = [
            pane for pane in panes if shown_id in str(pane.get("terminal_title") or "")
        ]
        if matches:
            return matches[0] if len(matches) == 1 else None
        if time.monotonic() >= deadline:
            return None
        time.sleep(PANE_TITLE_POLL_SECONDS)
