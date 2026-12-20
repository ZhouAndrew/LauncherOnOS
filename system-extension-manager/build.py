#!/usr/bin/env python3
"""Build the installable extensions and catalog the portable tools."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
from version import VERSION

# Ship only known manager code and checksum-pinned extension resources. Never
# copy arbitrary checkout contents (e.g. untracked credentials, .git or logs).
MANAGER_FILES = (
    'README.md', 'build.py', 'admin_session.py', 'execution.py', 'extensions.json',
    'lifecycle.py', 'manager.py', 'native_dialogs.py',
    'run.sh', 'system-extension-manager.desktop', 'tui.py', 'version.py',
)


def checked_source(relative):
    if not isinstance(relative, str) or not relative:
        raise ValueError('Invalid manager package input path')
    name = Path(relative)
    if name.is_absolute() or '..' in name.parts:
        raise ValueError('Manager package input escapes the source tree: ' + relative)
    path = ROOT / name
    if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(ROOT):
        raise ValueError('Manager package input is missing or linked: ' + relative)
    return path


def checked_pinned(relative, checksum):
    path = checked_source(relative)
    if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
        raise ValueError('Manager package input checksum mismatch: ' + relative)
    return path


def build_extensions():
    packages = ROOT / 'packages'
    packages.mkdir(exist_ok=True)
    definitions = [
        dict(id='zip-trash', name='ZIP and Trash', package='mint-toolbox-extension-zip-trash', version='0.4.6',
             description='Nemo: compress, verify, then move originals to Trash after confirmation. Close concurrent writers first. Preserves symbolic links without following their targets.'),
        dict(id='anki-time-travel', name='Anki Time Travel', package='anki-time-travel', version='0.1.6',
             launch=['/usr/bin/anki-time-travel', '--gui'],
             description='Publishes historical Anki PDF posts to WordPress, verifies dates and permalinks. Requires WP-CLI and an accessible WordPress site.'),
        dict(id='homebackup', name='HomeBackUp', package='mint-homebackup-extension', version='0.1.6',
             launch=['/usr/bin/homebackup-ext', 'gui'],
             description='Borg recovery backups with monthly scheduling, verification and up to 3 retained backup dates. Reuses an existing encrypted repository; configure from the Mint application menu. The /dev/sdc7 partition is not included.'),
        dict(id='link-provider', name='Link Provider', package='mint-link-provider-extension', version='0.3.0',
             launch=['/usr/bin/link-provider'],
             description='Manage custom desktop schemes and fixed commands. Authorize individual presets for password-verified LAN launches over HTTPS. HTTP links redirect to the secure run page.'),
        dict(id='wp-inbox-watcher', name='WordPress Inbox Watcher', package='wp-inbox-watcher', version='0.1.1',
             launch=['/usr/bin/wp-inbox-watcher'],
             description='Upload files to daily WordPress posts using WP-CLI or REST. Starts at desktop login with the desktop outbox.'),
    ]
    for item in definitions:
        source = ROOT / 'sources' / item['id']
        subprocess.run([sys.executable, str(source / 'build.py'), '--output-dir', str(packages)], check=True)
        deb = packages / f'{item["package"]}_{item["version"]}_all.deb'
        item['deb'] = str(deb.relative_to(ROOT))
        item['sha256'] = hashlib.sha256(deb.read_bytes()).hexdigest()
        files = sorted(p for p in source.iterdir() if p.is_file() and p.suffix != '.pyc' and p.name != 'BUILD-NOTES.md')
        item['source'] = dict(kind='bundled', requires=['python3', 'dpkg-deb', 'xz'],
            files={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
            argv=['python3', f'sources/{item["id"]}/build.py', '--output-dir', '{output}'])
    definitions.append(dict(
        id='security-updates', kind='portable', name='Security Updates',
        version='Built-in', script='sources/security-updates/security_updates.py',
        sha256=hashlib.sha256((ROOT / 'sources/security-updates/security_updates.py').read_bytes()).hexdigest(),
        description='Run one interactive command in a terminal; manually refresh and install trusted Ubuntu noble-security updates after review. No extension package or scheduled jobs. Kernel, NVIDIA, DKMS, firmware and boot packages are protected.'
    ))
    addons = [
        ('thunderbird-task-bulk-edit', '1.0.0', 'Thunderbird Task Bulk Edit',
         'Bulk edit task status, progress, priority and categories.',
         'f0aa6874d33bea1fcc87aa4ccae7ca1167189341283b85a9d50bf1eec4d27e70'),
        ('thunderbird-task-planner', '0.1.50', 'Thunderbird Task Planner',
         'Schedule tasks, synchronize reminders and record confirmed work.',
         '929e35c60963d7daeab79ace97e304e68d453c6fe9500e6e6ee63c94dfebfb0e'),
        ('thunderbird-taskfix', '0.3.3', 'Thunderbird TaskFix',
         'Recurring-safe task list editing for Thunderbird 153.',
         '4bad50938243f7479a475c032d4b59c5ea35fee1b3b05a8bbf17024b3b64b180'),
    ]
    for key, version, name, description, digest in addons:
        xpi = f'sources/{key}/{key}-{version}.xpi'
        if key == 'thunderbird-task-planner':
            xpi = 'sources/thunderbird-task-planner/thunderbird-task-planner-0.1.50-20261220T015547Z-80dfefe6d2a446e8a613b197c7524665.xpi'
        checked_pinned(xpi, digest)
        definitions.append(dict(id=key, kind='thunderbird-xpi', name=name, version=version,
                                xpi=xpi, sha256=digest, description=description))
    zip_path = 'sources/launcheronos-daily-log/launcheronos-daily-log-1.0.3.zip'
    digest = '230e906ba12c2d086e2a1dd2600e869fc30d7354252d6913ad454914fac3affd'
    checked_pinned(zip_path, digest)
    definitions.append(dict(id='launcheronos-daily-log', kind='wordpress-zip',
                            name='LauncherOnOS Daily Log REST', version='1.0.3',
                            zip=zip_path, sha256=digest,
                            description='Read and append to today’s WordPress diary via REST. Upload this native ZIP in WordPress.'))
    zip_path = 'sources/html-file-preview/html-file-preview-0.2.2-beta.1.zip'
    digest = 'e7bca58a6081b1e81de586bc7c0f7fa8b918cfeb92f8828a7d35024628fe7a1d'
    checked_pinned(zip_path, digest)
    definitions.append(dict(id='html-file-preview', kind='wordpress-zip', name='HTML File Preview',
                            version='0.2.2-beta.1', zip=zip_path, sha256=digest,
                            description='Preview same-site HTML files in Gutenberg. Upload the bundled ZIP in WordPress.'))
    zip_path = 'sources/local-print-tools/local-print-tools-2.0.0.zip'
    digest = 'cb00e1e9cd1e143a06d351f4aeff96974c10a8246ed87dc0f5959cb1aa2e3f91'
    checked_pinned(zip_path, digest)
    definitions.append(dict(id='local-print-tools', kind='wordpress-zip', name='Local Print Tools',
                            version='2.0.0', zip=zip_path, sha256=digest,
                            description='Export posts as HTML or print and save as PDF. Upload the bundled ZIP in WordPress.'))
    script = 'sources/mkv-merge/mkv_merge.py'
    definitions.append(dict(
        id='mkv-merge', kind='portable', name='MKV Merge', version='0.2.0',
        launch_mode='gui', script=script, sha256=hashlib.sha256((ROOT / script).read_bytes()).hexdigest(),
        description='Merge MKV recordings with per-video trimming and manual ordering. '
                    'The tool checks and installs missing media dependencies when opened.'
    ))
    (ROOT / 'extensions.json').write_text(json.dumps(definitions, indent=2) + '\n')
    return definitions


def build_manager(output_dir):
    output_dir = Path(output_dir).expanduser().resolve()
    if output_dir.is_relative_to(ROOT) and output_dir != ROOT / 'dist':
        raise ValueError('Choose an output folder outside the source tree, or use its dist folder')
    definitions = json.loads(checked_source('extensions.json').read_text())
    included = set(MANAGER_FILES)
    for relative in MANAGER_FILES:
        checked_source(relative)
    for item in definitions:
        if item.get('kind') == 'portable':
            checked_pinned(item['script'], item['sha256'])
            included.add(item['script'])
            continue
        artifact_key = {'thunderbird-xpi': 'xpi', 'wordpress-zip': 'zip'}.get(item.get('kind'))
        if artifact_key:
            checked_pinned(item[artifact_key], item['sha256'])
            included.add(item[artifact_key])
            continue
        checked_pinned(item['deb'], item['sha256'])
        included.add(item['deb'])
        recipe = item.get('source', {})
        pinned_files = recipe.get('files') if isinstance(recipe, dict) else None
        if not isinstance(pinned_files, dict) or not pinned_files:
            raise ValueError('Extension has no pinned source files: ' + item['id'])
        for relative, checksum in pinned_files.items():
            checked_pinned(relative, checksum)
            included.add(relative)
    output = output_dir / f'system-extension-manager_{VERSION}_all.deb'

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        stage.chmod(0o755)
        app = stage / 'usr/share/system-extension-manager'
        for relative in sorted(included):
            target = app / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(checked_source(relative), target)
        def write(path, text, mode=0o644):
            path = stage / path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
            path.chmod(mode)
        write('DEBIAN/control', f'''Package: system-extension-manager
Version: {VERSION}
Section: utils
Priority: optional
Architecture: all
Maintainer: ZhouAndrew <zhouandrew@users.noreply.github.com>
Depends: python3 (>= 3.10), python3-tk, dpkg, apt, pkexec, sudo
Description: Manage system extensions and native application add-ons
 Provides multiple-extension listing, install/remove controls, verified source
 builds, application launching, live logs, bundled installable extensions, native ZIP/XPI add-ons and portable Security Updates and MKV Merge tools.
''')
        write('usr/bin/system-extension-manager', '#!/bin/sh\nexec /usr/bin/python3 /usr/share/system-extension-manager/manager.py "$@"\n', 0o755)
        write('usr/bin/system-extension-manager-tui', '#!/bin/sh\nexec /usr/bin/python3 -I /usr/share/system-extension-manager/tui.py "$@"\n', 0o755)
        write('usr/share/applications/system-extension-manager.desktop', (ROOT / 'system-extension-manager.desktop').read_text())
        write('usr/share/doc/system-extension-manager/README.md', (ROOT / 'README.md').read_text())
        write('usr/share/doc/system-extension-manager/copyright', 'Copyright: 2026 ZhouAndrew\nLicense: GPL-2\n See /usr/share/common-licenses/GPL-2.\n')
        for path in sorted(stage.rglob('*'), reverse=True):
            if path.is_dir():
                path.chmod(0o755)
            os.utime(path, (1793404800, 1793404800))
        os.utime(stage, (1793404800, 1793404800))
        subprocess.run(['dpkg-deb', '-Zxz', '-z6', '--threads-max=1', '--root-owner-group', '--build', str(stage), str(output)],
                       check=True, env={**os.environ, 'SOURCE_DATE_EPOCH': '1793404800'})
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description='Build extension packages or optionally package the manager')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--extensions-only', action='store_true', help='rebuild bundled extension debs and their catalog only')
    action.add_argument('--package', action='store_true', help='explicitly build a manager deb without installing it')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'dist', help='output folder for --package')
    args = parser.parse_args(argv)
    if args.extensions_only:
        build_extensions()
        print('Extension packages and catalog updated. No manager package was built.')
    elif args.package:
        print('Built manager package: ' + str(build_manager(args.output_dir)))
    else:
        parser.print_help()
    return 0


if __name__ == '__main__':
    main()
