#!/usr/bin/env python3
"""Build a lightweight local index for image and video assets.

The script intentionally uses only the Python standard library.  FFmpeg is
optional: when present it provides accurate video metadata and representative
frames; on macOS Quick Look/SIPS are used as fallbacks for previews.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterable


IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".gif",
    ".tif", ".tiff", ".bmp", ".avif",
}
VIDEO_EXTENSIONS = {
    ".mov", ".mp4", ".m4v", ".avi", ".mkv", ".webm", ".wmv",
    ".flv", ".mpg", ".mpeg", ".3gp",
}
IGNORED_DIR_NAMES = {
    ".git", ".svn", ".hg", "node_modules", "__pycache__", ".cache",
}


def run(cmd: list[str], timeout: int = 30) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(cmd, text=True, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


def parse_number(value: Any) -> float | int | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() else number


def parse_fraction(value: str | None) -> float | None:
    if not value or value in {"0/0", "N/A"}:
        return None
    if "/" in value:
        left, right = value.split("/", 1)
        try:
            denominator = float(right)
            return round(float(left) / denominator, 4) if denominator else None
        except ValueError:
            return None
    return parse_number(value)  # type: ignore[return-value]


def mdls_value(path: Path, key: str) -> str | None:
    if not shutil.which("mdls"):
        return None
    result = run(["mdls", "-raw", "-name", key, str(path)], timeout=10)
    if not result or result.returncode != 0:
        return None
    value = result.stdout.strip()
    return None if not value or value == "(null)" else value


def image_dimensions(path: Path) -> tuple[int | None, int | None]:
    if shutil.which("sips"):
        result = run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)], timeout=10)
        if result and result.returncode == 0:
            width = re.search(r"pixelWidth:\s*(\d+)", result.stdout)
            height = re.search(r"pixelHeight:\s*(\d+)", result.stdout)
            return (int(width.group(1)) if width else None, int(height.group(1)) if height else None)
    return (
        int(mdls_value(path, "kMDItemPixelWidth") or 0) or None,
        int(mdls_value(path, "kMDItemPixelHeight") or 0) or None,
    )


def ffprobe_metadata(path: Path) -> dict[str, Any]:
    if not shutil.which("ffprobe"):
        return {}
    result = run([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ], timeout=45)
    if not result or result.returncode != 0:
        return {}
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        return {}
    streams = payload.get("streams") or []
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), {})
    duration = parse_number(video.get("duration")) or parse_number((payload.get("format") or {}).get("duration"))
    return {
        "width": video.get("width"),
        "height": video.get("height"),
        "duration_seconds": duration,
        "fps": parse_fraction(video.get("avg_frame_rate") or video.get("r_frame_rate")),
        "codec": video.get("codec_name"),
    }


def media_metadata(path: Path, kind: str) -> dict[str, Any]:
    if kind == "image":
        width, height = image_dimensions(path)
        return {
            "width": width,
            "height": height,
            "duration_seconds": None,
            "fps": None,
            "codec": None,
        }
    metadata = ffprobe_metadata(path)
    if metadata:
        return metadata
    return {
        "width": parse_number(mdls_value(path, "kMDItemPixelWidth")),
        "height": parse_number(mdls_value(path, "kMDItemPixelHeight")),
        "duration_seconds": parse_number(mdls_value(path, "kMDItemDurationSeconds")),
        "fps": None,
        "codec": None,
    }


def safe_id(relative_path: str) -> str:
    return hashlib.sha1(relative_path.encode("utf-8")).hexdigest()[:12]


def quicklook_preview(path: Path, destination: Path) -> Path | None:
    if not shutil.which("qlmanage"):
        return None
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="media-ql-") as temp:
        result = run(["qlmanage", "-t", "-s", "640", "-o", temp, str(path)], timeout=45)
        if not result or result.returncode != 0:
            return None
        candidates = sorted(Path(temp).glob("*.png"), key=lambda item: item.stat().st_mtime, reverse=True)
        if not candidates:
            return None
        shutil.copy2(candidates[0], destination)
        return destination


def image_preview(path: Path, destination: Path) -> Path | None:
    if shutil.which("sips"):
        result = run(["sips", "-Z", "640", "-s", "format", "png", str(path), "--out", str(destination)], timeout=30)
        if result and result.returncode == 0 and destination.exists():
            return destination
    return quicklook_preview(path, destination)


def video_previews(path: Path, destination_dir: Path, duration: float | int | None) -> list[dict[str, Any]]:
    destination_dir.mkdir(parents=True, exist_ok=True)
    if shutil.which("ffmpeg") and duration and float(duration) > 0:
        points = [0.0, 0.25, 0.5, 0.75, 0.95]
        previews: list[dict[str, Any]] = []
        for index, fraction in enumerate(points):
            timestamp = min(float(duration) * fraction, max(float(duration) - 0.1, 0.0))
            output = destination_dir / f"frame-{index:02d}.jpg"
            result = run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{timestamp:.3f}",
                "-i", str(path), "-frames:v", "1", "-vf", "scale=640:-2", "-y", str(output),
            ], timeout=60)
            if result and result.returncode == 0 and output.exists():
                previews.append({"timestamp_seconds": round(timestamp, 3), "path": str(output)})
        if previews:
            return previews
    fallback = destination_dir / "quicklook.png"
    preview = quicklook_preview(path, fallback)
    return [{"timestamp_seconds": 0, "path": str(preview)}] if preview else []


def iter_media(root: Path, output_dir: Path, allowed_extensions: set[str]) -> Iterable[tuple[Path, str]]:
    output_dir = output_dir.resolve()
    for current, dirs, files in os.walk(root):
        current_path = Path(current).resolve()
        dirs[:] = [
            directory for directory in dirs
            if directory not in IGNORED_DIR_NAMES and not directory.startswith(".")
        ]
        dirs[:] = [directory for directory in dirs if (current_path / directory).resolve() != output_dir]
        for filename in files:
            path = current_path / filename
            extension = path.suffix.lower()
            if extension not in allowed_extensions:
                continue
            kind = "image" if extension in IMAGE_EXTENSIONS else "video"
            yield path, kind


def parse_extensions(raw: str | None) -> set[str]:
    if not raw:
        return IMAGE_EXTENSIONS | VIDEO_EXTENSIONS
    return {item if item.startswith(".") else f".{item}" for item in raw.lower().split(",") if item.strip()}


def iso_timestamp(timestamp: float) -> str:
    return dt.datetime.fromtimestamp(timestamp, tz=dt.timezone.utc).isoformat()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, help="Root directory containing media assets")
    parser.add_argument("--output", help="Index directory; defaults to ROOT/.media-asset-index")
    parser.add_argument("--make-previews", action="store_true", help="Create image/video previews")
    parser.add_argument("--no-previews", action="store_true", help="Do not create previews")
    parser.add_argument("--extensions", help="Comma-separated extensions, e.g. mp4,mov,jpg")
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        print(f"Root directory not found: {root}", file=sys.stderr)
        return 2
    output_dir = Path(args.output).expanduser().resolve() if args.output else root / ".media-asset-index"
    output_dir.mkdir(parents=True, exist_ok=True)
    previews_enabled = args.make_previews and not args.no_previews
    preview_root = output_dir / "previews"
    if previews_enabled:
        preview_root.mkdir(parents=True, exist_ok=True)

    assets: list[dict[str, Any]] = []
    extensions = parse_extensions(args.extensions)
    for path, kind in iter_media(root, output_dir, extensions):
        relative = path.relative_to(root).as_posix()
        try:
            stat = path.stat()
        except OSError:
            continue
        metadata = media_metadata(path, kind)
        asset_id = safe_id(relative)
        record: dict[str, Any] = {
            "id": asset_id,
            "kind": kind,
            "path": str(path),
            "relative_path": relative,
            "filename": path.name,
            "extension": path.suffix.lower().lstrip("."),
            "size_bytes": stat.st_size,
            "modified_at": iso_timestamp(stat.st_mtime),
            **metadata,
            "preview": None,
            "preview_frames": [],
            "search_text": f"{relative} {path.stem}".lower(),
        }
        if previews_enabled:
            asset_preview_dir = preview_root / asset_id
            if kind == "image":
                preview = image_preview(path, asset_preview_dir / "preview.png")
                record["preview"] = str(preview) if preview else None
            else:
                record["preview_frames"] = video_previews(path, asset_preview_dir, metadata.get("duration_seconds"))
                if record["preview_frames"]:
                    record["preview"] = record["preview_frames"][0]["path"]
        assets.append(record)

    payload = {
        "schema_version": 1,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "root": str(root),
        "tools": {name: bool(shutil.which(name)) for name in ("ffprobe", "ffmpeg", "sips", "qlmanage")},
        "asset_count": len(assets),
        "assets": sorted(assets, key=lambda item: item["relative_path"].lower()),
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    index_path = output_dir / "index.json"
    index_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Indexed {len(assets)} assets")
    print(f"Index: {index_path}")
    if not shutil.which("ffmpeg"):
        print("Note: ffmpeg is not installed; video previews may be limited to Quick Look thumbnails.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
