#!/usr/bin/env python3
"""Search the JSON index produced by scan_media.py.

This is a lexical shortlist, not a computer-vision model.  The skill uses the
shortlist to decide which previews to inspect visually before replying.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


def tokenize(text: str) -> list[str]:
    text = text.lower()
    tokens = re.findall(r"[a-z0-9_]+", text)
    for sequence in re.findall(r"[\u3400-\u9fff]+", text):
        if sequence:
            tokens.append(sequence)
            tokens.extend(sequence)
            tokens.extend(sequence[index:index + 2] for index in range(len(sequence) - 1))
    # Preserve order but remove duplicates.
    return list(dict.fromkeys(token for token in tokens if token))


def number(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def matches_filters(asset: dict[str, Any], args: argparse.Namespace) -> bool:
    if args.kind and asset.get("kind") != args.kind:
        return False
    width, height = number(asset.get("width")), number(asset.get("height"))
    if args.orientation:
        if not width or not height:
            return False
        actual = "landscape" if width > height else "portrait" if height > width else "square"
        if actual != args.orientation:
            return False
    duration = number(asset.get("duration_seconds"))
    if args.min_duration is not None and (duration is None or duration < args.min_duration):
        return False
    if args.max_duration is not None and (duration is None or duration > args.max_duration):
        return False
    return True


def score_asset(asset: dict[str, Any], query_tokens: list[str]) -> float:
    filename = str(asset.get("filename", "")).lower()
    path = str(asset.get("relative_path", "")).lower()
    blob = " ".join([
        str(asset.get("search_text", "")),
        filename,
        path,
        str(asset.get("extension", "")),
        str(asset.get("kind", "")),
    ]).lower()
    score = 0.0
    for token in query_tokens:
        if token in filename:
            score += 6.0
        elif token in path:
            score += 4.0
        elif token in blob:
            score += 2.0
    return score


def describe(asset: dict[str, Any], score: float) -> str:
    dimensions = ""
    if asset.get("width") and asset.get("height"):
        dimensions = f"{asset['width']}x{asset['height']}"
    duration = ""
    if asset.get("duration_seconds") is not None:
        duration = f"{float(asset['duration_seconds']):.1f}s"
    details = ", ".join(item for item in (asset.get("kind"), dimensions, duration) if item)
    preview = asset.get("preview") or "-"
    return f"[{score:.1f}] {asset.get('path')} | {details} | preview: {preview}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", required=True, help="Path to index.json")
    parser.add_argument("--query", default="", help="Natural-language keywords")
    parser.add_argument("--kind", choices=("image", "video"))
    parser.add_argument("--orientation", choices=("landscape", "portrait", "square"))
    parser.add_argument("--min-duration", type=float)
    parser.add_argument("--max-duration", type=float)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    index_path = Path(args.index).expanduser()
    if not index_path.is_file():
        print(f"Index not found: {index_path}", file=sys.stderr)
        return 2
    try:
        payload = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Cannot read index: {exc}", file=sys.stderr)
        return 2
    assets = [asset for asset in payload.get("assets", []) if matches_filters(asset, args)]
    query_tokens = tokenize(args.query)
    ranked = []
    for asset in assets:
        score = score_asset(asset, query_tokens) if query_tokens else 0.0
        ranked.append((score, asset))
    ranked.sort(key=lambda pair: (-pair[0], str(pair[1].get("relative_path", "")).lower()))
    ranked = ranked[:max(args.limit, 0)]
    if args.as_json:
        print(json.dumps([
            {"score": round(score, 3), **asset} for score, asset in ranked
        ], ensure_ascii=False, indent=2))
    else:
        print(f"Index root: {payload.get('root', '-')}")
        print(f"Candidates: {len(ranked)} / {len(assets)} filtered assets")
        for score, asset in ranked:
            print(describe(asset, score))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
