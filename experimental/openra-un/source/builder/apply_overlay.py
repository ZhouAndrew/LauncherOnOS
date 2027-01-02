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
for rel in ("rules/un.yaml", "rules/un-autodeployer-yaml-compat.yaml", "rules/un-faction.yaml", "rules/ai.yaml", "scripts/ca-automation.lua", "weapons/un.yaml", "sequences/un.yaml", "fluent/un-peace.ftl"):
    src = overlay / rel
    dst = mod / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)

# Keep the CA 1.10 manifests and add only the UN inputs they enumerate.
content = mod / "mod.content.yaml"
add_line(content, "ca|rules/un.yaml", "\tca|rules/encyclopedia.yaml")
add_line(content, "ca|rules/un-autodeployer-yaml-compat.yaml", "\tca|rules/un.yaml")
add_line(content, "ca|rules/un-faction.yaml", "\tca|rules/un-autodeployer-yaml-compat.yaml")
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

# Register UN directly on the CA 1.10 World actor. Some CA builds use the
# ContentInstaller manifest for map rules but do not merge a second ^BaseWorld
# declaration into the default World actor. Keeping this explicit prevents the
# faction from disappearing from the real skirmish lobby.
world = mod / "rules/world.yaml"
world_text = world.read_text()
world_block = "\tFaction@UN:\n\t\tName: faction-un-peace.name\n\t\tInternalName: un\n\t\tSelectable: True\n\t\tSide: Earth\n\t\tDescription: faction-un-peace.description\n"
if "\tInternalName: un\n" not in world_text:
    world_anchor = "World:\n\tInherits: ^BaseWorld\n"
    base_anchor = "^BaseWorld:\n"
    if world_anchor not in world_text or base_anchor not in world_text:
        raise SystemExit(f"anchor not found in {world}")
    # Put the faction in both the base actor and the concrete World actor.
    # CA's Include/MiniYaml merge order varies between packaged builds; the
    # duplicate is intentional and prevents a later World block from hiding it.
    world_text = world_text.replace(base_anchor, base_anchor + world_block, 1)
    world_text = world_text.replace(world_anchor, world_anchor + world_block, 1)
    world.write_text(world_text)

# The CA launcher loads the visible game rules through the auxiliary
# ca-content mod. Register the additive UN files there too, otherwise the
# faction can pass Utility checks yet remain absent from the real lobby.
content_mod = mod.parent / "ca-content" / "mod.yaml"
if content_mod.exists():
    ct = content_mod.read_text()
    for line, anchor_line in (("\tca|rules/un.yaml", "\tcontent|rules.yaml"),
                              ("\tca|sequences/un.yaml", "\tcontent|rules.yaml"),
                              ("\tca|weapons/un.yaml", "\tcontent|rules.yaml")):
        if line not in ct:
            pos = ct.find(anchor_line)
            if pos < 0:
                raise SystemExit(f"anchor not found in {content_mod}: {anchor_line}")
            end = ct.find("\n", pos)
            ct = ct[:end+1] + line + "\n" + ct[end+1:]
    content_mod.write_text(ct)

# Add the atlas aliases needed by the UN faction if absent.
text = chrome.read_text()
anchor = "\t\tRandomAllies: 0, 16, 30, 15"
extra = "\t\tallies.united: 31, 16, 30, 15\n\t\tsoviet.united: 31, 32, 30, 15\n\t\tgdi.united: 31, 48, 30, 15\n\t\tnod.united: 31, 64, 30, 15\n\t\tscrin.united: 31, 80, 30, 15\n\t\tunf: 31, 16, 30, 15\n\t\tun: 31, 16, 30, 15\n"
if "\t\tun: 31, 16, 30, 15" not in text and anchor in text:
    text = text.replace(anchor, extra + anchor, 1)
    chrome.write_text(text)

print(f"Applied additive UN overlay to {mod}")
