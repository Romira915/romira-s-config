#!/usr/bin/env python3
"""Claude Code Stop hook: when the user writes in Japanese, block the end of a turn whose user-facing
text contains English prose, and ask for a Japanese rewrite.

How: read the transcript, find the last prompt the user typed, and check every assistant text block
after it (progress notes before tool calls included) line by line. Code, URLs, paths and identifiers
are removed before counting letters, so Japanese prose with technical terms passes.
Why at most one block per turn (stop_hook_active): a false positive must not trap the session in a loop.
"""
from __future__ import annotations

import json
import re
import sys
from typing import Any, Iterable, Optional

JA_RE = re.compile(r"[぀-ヿ㐀-䶿一-鿿ｦ-ﾟ]")
LATIN_RE = re.compile(r"[A-Za-z]")
ASKS_FOR_ENGLISH_RE = re.compile(r"英語|英文|English|in English", re.I)
NOISE_RE = re.compile(
    r"`[^`\n]*`"                    # inline code
    r"|https?://\S+"                # URLs
    r"|(?:~|\.{0,2})?/[\w.@~+-]+(?:/[\w.@~+-]*)*"  # paths
    r"|\b[\w.-]+\.(?:py|ya?ml|json|md|toml|sh|ts|js|diff|sha256)\b"  # file names
    r"|\b[0-9a-f]{7,64}\b"          # hashes
    r"|\b\w+_\w+\b"                 # snake_case identifiers
)
MIN_LATIN = 40
JA_WEIGHT = 6


def _text_of(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def _is_typed_prompt(row: dict) -> bool:
    if row.get("type") != "user" or row.get("isMeta"):
        return False
    content = (row.get("message") or {}).get("content")
    if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
        return False
    text = _text_of(content).strip()
    return bool(text) and not text.startswith("<")


def english_lines(text: str) -> list[str]:
    """Lines of prose written in English (code blocks and technical tokens excluded)."""
    body = re.sub(r"```.*?```", "", text, flags=re.S)
    found = []
    for line in body.splitlines():
        prose = NOISE_RE.sub(" ", line)
        latin = len(LATIN_RE.findall(prose))
        if latin >= MIN_LATIN and len(JA_RE.findall(prose)) * JA_WEIGHT < latin:
            found.append(line.strip())
    return found


def verdict(rows: list[dict], stop_hook_active: bool) -> Optional[str]:
    """Reason to block the stop, or None to let the turn end."""
    if stop_hook_active:
        return None
    prompt_at = next((i for i in range(len(rows) - 1, -1, -1) if _is_typed_prompt(rows[i])), None)
    if prompt_at is None:
        return None
    prompt = _text_of(rows[prompt_at]["message"]["content"])
    if not JA_RE.search(prompt) or ASKS_FOR_ENGLISH_RE.search(prompt):
        return None
    offending: list[str] = []
    for row in rows[prompt_at + 1:]:
        if row.get("type") == "assistant":
            offending += english_lines(_text_of((row.get("message") or {}).get("content")))
    if not offending:
        return None
    examples = "\n".join(f"- {line[:120]}" for line in offending[:3])
    return (
        "ユーザーは日本語で話しているのに、このターンのユーザー向けの文章に英語の行があります。\n"
        f"{examples}\n"
        "英語で書いた内容（途中経過を含む）を、要約や省略をせずに日本語で書き直して出力してください。"
        "以後の途中経過の一文も日本語で書いてください。"
        "ただし、ユーザーが求めた英語の成果物（外部宛ての文面など）は書き直さず、その旨を日本語で一言添えてください。"
    )


def read_rows(path: str) -> list[dict]:
    rows = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    return rows


def main(stdin: Iterable[str] = sys.stdin) -> int:
    try:
        event = json.loads("".join(stdin))
        rows = read_rows(event["transcript_path"])
    except (ValueError, KeyError, OSError):
        return 0  # a broken hook must not stop the session
    reason = verdict(rows, bool(event.get("stop_hook_active")))
    if reason:
        print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
