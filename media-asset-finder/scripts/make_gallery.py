#!/usr/bin/env python3
"""Create a simple local HTML gallery from a media index."""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path


def file_uri(path: str | None) -> str:
    if not path:
        return ""
    return Path(path).expanduser().resolve().as_uri()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", required=True, help="Path to index.json")
    parser.add_argument("--output", help="HTML output path; defaults to INDEX_DIR/gallery.html")
    parser.add_argument("--limit", type=int, default=0, help="Limit assets (0 means all)")
    args = parser.parse_args()

    index_path = Path(args.index).expanduser().resolve()
    payload = json.loads(index_path.read_text(encoding="utf-8"))
    assets = payload.get("assets", [])
    if args.limit > 0:
        assets = assets[:args.limit]
    output = Path(args.output).expanduser().resolve() if args.output else index_path.parent / "gallery.html"
    cards = []
    for asset in assets:
        preview = asset.get("preview")
        if not preview and asset.get("preview_frames"):
            preview = asset["preview_frames"][0].get("path")
        image = (
            f'<img loading="lazy" src="{html.escape(file_uri(preview), quote=True)}" '
            f'alt="{html.escape(asset.get("relative_path", ""), quote=True)}">'
            if preview else '<div class="missing">No preview</div>'
        )
        duration = asset.get("duration_seconds")
        details = " · ".join(str(value) for value in (
            asset.get("kind"),
            f"{asset.get('width')}×{asset.get('height')}" if asset.get("width") else None,
            f"{float(duration):.1f}s" if duration is not None else None,
        ) if value)
        cards.append(
            f'<article><a href="{html.escape(Path(asset["path"]).resolve().as_uri(), quote=True)}">{image}</a>'
            f'<h3>{html.escape(asset.get("relative_path", ""))}</h3><p>{html.escape(details)}</p></article>'
        )
    document = f"""<!doctype html>
<meta charset="utf-8">
<title>Media Asset Gallery</title>
<style>
body {{ font-family: -apple-system, BlinkMacSystemFont, sans-serif; margin: 24px; background: #f5f5f5; }}
main {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 16px; }}
article {{ background: white; padding: 10px; border-radius: 8px; box-shadow: 0 1px 5px #0002; overflow: hidden; }}
img, .missing {{ width: 100%; height: 160px; object-fit: contain; background: #222; color: white; display: block; }}
h3 {{ font-size: 13px; overflow-wrap: anywhere; margin: 9px 0 4px; }} p {{ font-size: 12px; color: #666; margin: 0; }}
</style>
<h1>Media Asset Gallery</h1>
<p>{len(assets)} assets · root: {html.escape(str(payload.get('root', '')))}</p>
<main>{''.join(cards)}</main>
"""
    output.write_text(document, encoding="utf-8")
    print(f"Gallery: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
