#!/usr/bin/env python3
"""Create a CA 1.10 test map with UN normal bots in every combat slot."""
from pathlib import Path
import shutil, subprocess, sys, tempfile
if len(sys.argv) != 3:
    raise SystemExit(f"usage: {sys.argv[0]} BASE_ORAMAP OUT_ORAMAP")
base, out = map(Path, sys.argv[1:])
with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    subprocess.run(["unzip", "-q", str(base.resolve()), "-d", str(td)], check=True)
    p = td / "map.yaml"
    text = p.read_text()
    text = text.replace("RequiresMod: ra", "RequiresMod: ca")
    for slot in ("Multi0", "Multi1", "Multi2", "Multi3"):
        marker = f"\tPlayerReference@{slot}:"
        start = text.index(marker)
        end = text.find("\n\tPlayerReference@", start + 1)
        if end < 0:
            end = len(text)
        block = text[start:end]
        block = block.replace("\t\tFaction: Random", "\t\tBot: normal\n\t\tFaction: un")
        enemies = ", ".join(other for other in ("Multi0", "Multi1", "Multi2", "Multi3") if other != slot) + ", Creeps"
        if "\n\t\tEnemies:" in block:
            import re
            block = re.sub(r"\n\t\tEnemies:.*", "\n\t\tEnemies: " + enemies, block)
        else:
            block += "\n\t\tEnemies: " + enemies
        text = text[:start] + block + text[end:]
    p.write_text(text)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists(): out.unlink()
    subprocess.run(["zip", "-q", "-X", str(out.resolve()), "map.yaml", "map.bin", "map.png"], cwd=td, check=True)
