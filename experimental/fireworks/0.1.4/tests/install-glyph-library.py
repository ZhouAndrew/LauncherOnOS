#!/usr/bin/env python3
"""Install/download the optional CJK glyph source and regenerate map glyphs.

The map never downloads at game runtime. This script prepares the glyph library
before the ORAMAP is packed, then the generated 16x16 glyph data is embedded in
fireworks.lua. If the download is unavailable, pass --font pointing at an
already-installed font; the map's unknown-glyph fallback remains available.
"""
from __future__ import annotations
import argparse
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

DEFAULT_FONT_URL = (
    "https://raw.githubusercontent.com/notofonts/noto-cjk/main/"
    "Sans/OTF/SimplifiedChinese/NotoSansCJKsc-Regular.otf"
)
DEFAULT_CACHE = Path.home() / ".cache" / "openra-fireworks" / "fonts"

def download(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    print(f"Downloading glyph font: {url}")
    with urllib.request.urlopen(url, timeout=30) as response, temporary.open("wb") as out:
        shutil.copyfileobj(response, out)
    temporary.replace(destination)

def main() -> int:
    parser = argparse.ArgumentParser(description="Install/download the fireworks glyph library and regenerate Lua glyphs")
    parser.add_argument("script", type=Path, nargs="?", default=Path("fireworks-showcase/fireworks.lua"))
    parser.add_argument("--text", default="新年快乐！", help="UTF-8 text to include in the generated glyph set")
    parser.add_argument("--font", type=Path, help="Use an existing TTF/OTF/TTC instead of downloading")
    parser.add_argument("--font-url", default=DEFAULT_FONT_URL, help="Font URL used when --font is absent")
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--index", type=int, default=0, help="TTC face index; ignored by most OTF files")
    parser.add_argument("--offline", action="store_true", help="Never download; require --font or a cached font")
    args = parser.parse_args()

    if args.font:
        font = args.font.expanduser().resolve()
    else:
        cached = args.cache_dir.expanduser() / "NotoSansCJKsc-Regular.otf"
        if not cached.exists():
            if args.offline:
                parser.error(f"offline mode requested and cached font is missing: {cached}")
            download(args.font_url, cached)
        font = cached

    if not font.is_file():
        parser.error(f"font not found: {font}")
    generator = Path(__file__).with_name("generate-glyphs.py")
    command = [sys.executable, str(generator), str(args.script), "--text", args.text, "--font", str(font), "--index", str(args.index)]
    subprocess.run(command, check=True)
    print(f"Glyph library ready: {font}")
    print("The generated glyphs are embedded in fireworks.lua; runtime does not need network access.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
