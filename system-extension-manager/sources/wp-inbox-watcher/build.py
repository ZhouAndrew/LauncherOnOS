#!/usr/bin/python3
"""Build the WordPress Inbox Watcher extension package."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
PACKAGE = "wp-inbox-watcher"
VERSION = "0.1.0"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir.resolve() / f"{PACKAGE}_{VERSION}_all.deb"
    with tempfile.TemporaryDirectory() as temporary:
        stage = Path(temporary)
        stage.chmod(0o755)

        def write(relative, text, mode=0o644):
            path = stage / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            path.chmod(mode)

        write("DEBIAN/control", f"""Package: {PACKAGE}
Version: {VERSION}
Architecture: all
Section: utils
Priority: optional
Maintainer: ZhouAndrew <zhouandrew@users.noreply.github.com>
Depends: python3 (>= 3.10), python3-tk, coreutils
Description: Watch a folder and publish incoming files to WordPress
 Includes per-user folder and login startup settings.
""")
        write("usr/bin/wp-inbox-watcher", """#!/bin/sh
set -eu
bindir=$(dirname -- "$(readlink -f -- "$0")")
exec /usr/bin/python3 -Es "$bindir/../lib/wp-inbox-watcher/settings.py" "$@"
""", 0o755)
        private = stage / "usr/lib/wp-inbox-watcher"
        private.mkdir(parents=True)
        for name in ("settings.py", "wp_inbox_watcher.py"):
            shutil.copyfile(ROOT / name, private / name)
            (private / name).chmod(0o644)
        write("usr/share/applications/wp-inbox-watcher.desktop",
              (ROOT / "wp-inbox-watcher.desktop").read_text(encoding="utf-8"))
        for path in [*stage.rglob("*"), stage]:
            os.utime(path, (1793404800, 1793404800))
        subprocess.run(["dpkg-deb", "-Zxz", "-z6", "--threads-max=1", "--root-owner-group",
                        "--build", stage, output], check=True,
                       env={**os.environ, "SOURCE_DATE_EPOCH": "1793404800"})
    print(output)


if __name__ == "__main__":
    main()
