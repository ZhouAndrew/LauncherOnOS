#!/usr/bin/env python3
"""Build the independently installable WordPress Inbox Watcher extension."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
PACKAGE = 'wp-inbox-watcher'
VERSION = '0.1.0'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir.resolve() / f'{PACKAGE}_{VERSION}_all.deb'
    epoch = 1793404800
    with tempfile.TemporaryDirectory() as directory:
        stage = Path(directory)
        stage.chmod(0o755)
        control = stage / 'DEBIAN/control'
        control.parent.mkdir()
        control.write_text(f'''Package: {PACKAGE}
Version: {VERSION}
Section: utils
Priority: optional
Architecture: all
Maintainer: ZhouAndrew <zhouandrew@users.noreply.github.com>
Depends: python3 (>= 3.10), python3-tk
Description: Upload inbox files to daily WordPress posts
 Watches a user-selected folder and verifies uploaded attachments and log blocks.
''', encoding='utf-8')
        command = stage / 'usr/bin/wp-inbox-watcher'
        command.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / 'wp_inbox_watcher.py', command)
        command.chmod(0o755)
        desktop = stage / 'usr/share/applications/wp-inbox-watcher.desktop'
        desktop.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / desktop.name, desktop)
        for path in sorted(stage.rglob('*'), reverse=True):
            os.utime(path, (epoch, epoch))
        os.utime(stage, (epoch, epoch))
        subprocess.run(
            ['dpkg-deb', '-Zxz', '-z6', '--threads-max=1', '--root-owner-group',
             '--build', str(stage), str(output)],
            check=True, env={**os.environ, 'SOURCE_DATE_EPOCH': str(epoch)},
        )


if __name__ == '__main__':
    main()
