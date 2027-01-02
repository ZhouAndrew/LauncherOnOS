#!/usr/bin/env python3
from pathlib import Path
import shutil, subprocess, sys, tempfile

if len(sys.argv) != 3:
    raise SystemExit(f"usage: {sys.argv[0]} BASE_ORAMAP OUT_ORAMAP")
base = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).resolve()
with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    subprocess.run(["unzip", "-q", str(base), "-d", str(td)], check=True)
    p = td / "map.yaml"
    s = p.read_text()
    s = s.replace("RequiresMod: ra", "RequiresMod: ca")
    s = s.replace("\tPlayerReference@Multi0:\n\t\tName: Multi0\n\t\tPlayable: True\n\t\tFaction: Random", "\tPlayerReference@Multi0:\n\t\tName: Multi0\n\t\tPlayable: True\n\t\tFaction: un")
    s = s.replace("\tPlayerReference@Multi1:\n\t\tName: Multi1\n\t\tPlayable: True\n\t\tFaction: Random", "\tPlayerReference@Multi1:\n\t\tName: Multi1\n\t\tPlayable: True\n\t\tBot: normal\n\t\tFaction: un")
    s = s.replace("\tPlayerReference@Multi2:\n\t\tName: Multi2\n\t\tPlayable: True\n\t\tFaction: Random", "\tPlayerReference@Multi2:\n\t\tName: Multi2\n\t\tPlayable: True\n\t\tBot: hard\n\t\tFaction: un")
    p.write_text(s)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists(): out.unlink()
    subprocess.run(["zip", "-q", "-X", str(out), "map.yaml", "map.bin", "map.png"], cwd=td, check=True)
