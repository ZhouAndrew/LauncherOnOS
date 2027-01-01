#!/usr/bin/env python3
"""Apply the UN 1.10 overlay without replacing the CA 1.10 manifest/UI wholesale.
The historical 1.08.2 overlay files are kept under historical-overlay-1.08.2.
"""
from pathlib import Path
import shutil
import sys

root = Path(__file__).resolve().parent
mod = Path(sys.argv[1]).resolve()
overlay = root / "overlay"

def add_line(path: Path, line: str, anchor: str):
    text = path.read_text()
    if line in text:
        return
    pos = text.find(anchor)
    if pos < 0:
        raise SystemExit(f"anchor not found in {path}: {anchor}")
    end = text.find("\n", pos)
    if end < 0:
        end = len(text)
    text = text[:end+1] + "\t" + line + "\n" + text[end+1:]
    path.write_text(text)

# Copy files which are additive and are not manifests.
for rel in ("rules/un.yaml", "rules/ai.yaml", "scripts/ca-automation.lua", "weapons/un.yaml", "sequences/un.yaml", "fluent/un-peace.ftl"):
    src = overlay / rel
    dst = mod / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)

# Keep the CA 1.10 manifests and add only the UN inputs they enumerate.
content = mod / "mod.content.yaml"
add_line(content, "ca|rules/un.yaml", "\tca|rules/encyclopedia.yaml")
add_line(content, "ca|sequences/un.yaml", "\tca|sequences/upgrades.yaml")
add_line(content, "ca|weapons/un.yaml", "\tca|weapons/scrin.yaml")

manifest = mod / "mod.yaml"
add_line(manifest, "ca|fluent/un-peace.ftl", "\tca|fluent/rules.ftl")

# Append the additive UN chrome definitions, preserving the 1.10 chrome file.
chrome = mod / "chrome.yaml"
source = (root / "historical-overlay-1.08.2" / "chrome.yaml").read_text()
marker = "# UN faction UI (local original CA chrome assets)"
if marker not in chrome.read_text() and marker in source:
    block = source[source.index(marker):]
    with chrome.open("a") as f:
        f.write("\n" + block.rstrip() + "\n")

# Add the atlas aliases needed by the UN faction if absent.
text = chrome.read_text()
anchor = "\t\tRandomAllies: 0, 16, 30, 15"
extra = "\t\tallies.united: 31, 16, 30, 15\n\t\tsoviet.united: 31, 32, 30, 15\n\t\tgdi.united: 31, 48, 30, 15\n\t\tnod.united: 31, 64, 30, 15\n\t\tscrin.united: 31, 80, 30, 15\n\t\tunf: 31, 16, 30, 15\n\t\tun: 31, 16, 30, 15\n"
if "\t\tun: 31, 16, 30, 15" not in text and anchor in text:
    text = text.replace(anchor, extra + anchor, 1)
    chrome.write_text(text)

print(f"Applied additive UN overlay to {mod}")
