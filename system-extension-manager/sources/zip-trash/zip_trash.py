#!/usr/bin/python3
"""Nemo verified ZIP and Trash; CLI preserves originals unless explicitly requested. Trash is not atomic."""
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import zipfile

if Path(__file__).parent == Path("/usr/bin"):
    sys.path.insert(0, "/usr/lib/system-extensions/zip-trash")
from execution import OperationLog, run_operation_window


def digest(stream):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        h.update(chunk)
    return h.hexdigest()


def snapshot(paths):
    result = {}
    def visit(path, name):
        before = path.lstat()
        if stat.S_ISLNK(before.st_mode):
            # Preserve the link text, including dangling targets; never traverse it.
            target = os.fsencode(os.readlink(path))
            after = path.lstat()
            fields = ('st_dev', 'st_ino', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
            if any(getattr(before, field) != getattr(after, field) for field in fields):
                raise ValueError('Symbolic link changed while reading: ' + str(path))
            result[name] = ('symlink', target)
        elif stat.S_ISDIR(before.st_mode):
            result[name + '/'] = None
            for child in sorted(path.iterdir()):
                visit(child, name + '/' + child.name)
        elif stat.S_ISREG(before.st_mode):
            with path.open('rb') as stream:
                value = digest(stream)
            after = path.lstat()
            fields = ('st_dev', 'st_ino', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
            if any(getattr(before, field) != getattr(after, field) for field in fields):
                raise ValueError('File changed while reading: ' + str(path))
            result[name] = value
        else:
            raise ValueError('Device, socket, or special file is unsupported: ' + str(path))
    for path in paths:
        visit(path, path.name)
    return result


def archive_and_trash(inputs, run=subprocess.run, report=lambda text: None, *, trash_originals=False):
    paths = [Path(os.path.abspath(p)) for p in inputs]
    if not paths or len(set(paths)) != len(paths):
        raise ValueError('Select nonduplicate files or folders')
    parent = paths[0].parent
    if any(p.parent != parent or p == parent for p in paths):
        raise ValueError('Select files or folders from the same directory')
    report("Reading original file contents")
    original = snapshot(paths)
    base = paths[0].name if len(paths) == 1 else 'Archive'
    # A private directory on the same filesystem allows no-clobber publication.
    with tempfile.TemporaryDirectory(prefix='.mint-toolbox-zip-', dir=parent) as temporary:
        staged = Path(temporary) / 'archive.zip'
        report('Compressing with system zip')
        run(['/usr/bin/zip', '-r', '-y', str(staged), '--',
             *['./' + p.name for p in paths]], cwd=parent, check=True)
        report('Testing ZIP integrity with system unzip')
        run(['/usr/bin/unzip', '-t', str(staged)], check=True)
        report('Comparing ZIP contents with original files')
        with zipfile.ZipFile(staged) as archive:
            actual = {}
            for entry in archive.infolist():
                name = entry.filename.removeprefix('./')
                if name in actual:
                    raise ValueError('ZIP contains duplicate entries. Originals retained.')
                with archive.open(entry) as stream:
                    if stat.S_ISLNK(entry.external_attr >> 16):
                        actual[name] = ('symlink', stream.read())
                    else:
                        actual[name] = None if entry.is_dir() else digest(stream)
        if actual != original or snapshot(paths) != original:
            raise ValueError('ZIP content differs or originals changed. Originals retained.')
        with staged.open('rb') as stream:
            os.fsync(stream.fileno())
        report('Publishing verified archive without overwriting existing files')
        number = 0
        while True:
            suffix = '' if number == 0 else f' ({number})'
            target = parent / (base + suffix + '.zip')
            try:
                os.link(staged, target)
                break
            except FileExistsError:
                number += 1
        fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        if not trash_originals:
            report('Archive verified. Originals retained; concurrent writers cannot be safely excluded.')
            return target
        # WARNING: opt-in Trash is not atomic with snapshot validation. Open
        # writers can change data after this check; never claim otherwise.
        report('WARNING: explicit Trash requested. Close all writers; new data may not be in the ZIP.')
        # Never fall back to rm. Failed/partial trash keeps the verified ZIP.
        try:
            if snapshot(paths) != original:
                raise ValueError('Originals changed after compression. Originals retained.')
            report('Moving originals to the system Trash')
            remaining = list(paths)
            while remaining:
                path = remaining[0]
                # A later input may change while an earlier one is being
                # moved. Re-read each remaining input before every move.
                for candidate in remaining:
                    current = snapshot([candidate])
                    expected = {
                        key: value for key, value in original.items()
                        if key == candidate.name or key.startswith(candidate.name + '/')
                    }
                    if current != expected:
                        raise ValueError('Source changed during Trash operation: ' + str(candidate))
                run(['/usr/bin/gio', 'trash', '--', str(path)], check=True)
                if os.path.lexists(path):
                    raise RuntimeError('Trash reported success but the source still exists: ' + str(path))
                report('Verified source removed from original location: ' + str(path))
                remaining.pop(0)
        except Exception as exc:
            raise RuntimeError(f'ZIP saved to {target}; Trash may be partially complete: {exc}') from exc
        return target


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Create a verified ZIP; move originals to Trash only with --trash-originals (selected by the Nemo action)')
    parser.add_argument('--gui', action='store_true')
    parser.add_argument('--trash-originals', action='store_true', help='WARNING: opt in to non-atomic Trash; close all writers first')
    parser.add_argument('paths', nargs='+')
    args = parser.parse_args()
    if args.gui:
        import tkinter as tk
        from tkinter import messagebox
        confirm = tk.Tk()
        confirm.withdraw()
        accepted = messagebox.askyesno('Compress to ZIP and delete' if args.trash_originals else 'Create verified ZIP',
            ('Compress and verify the selected files, then move originals to the system Trash?\nConcurrent writes may be missing from the ZIP. Close all writers first.' if args.trash_originals else 'Create a verified ZIP and KEEP all originals?') + '\nSymbolic links are stored as links. Commands and output remain visible.', parent=confirm)
        confirm.destroy()
        if not accepted:
            return 0
        return run_operation_window('ZIP and Trash' if args.trash_originals else 'Create verified ZIP',
            lambda log: archive_and_trash(args.paths, log.run, log.stage, trash_originals=args.trash_originals))
    if args.trash_originals:
        print('WARNING: Trash is not atomic with file validation. Close all writers. Originals may contain newer data than the ZIP.', file=sys.stderr)
    log = OperationLog('ZIP and Trash')
    try:
        target = archive_and_trash(args.paths, log.run, log.stage, trash_originals=args.trash_originals)
        log.stage(('ZIP created; originals moved to Trash: ' if args.trash_originals else 'ZIP created; originals retained: ') + str(target))
        return 0
    except Exception as exc:
        log.stage('FAILED: ' + str(exc))
        return 1
    finally:
        log.close()


if __name__ == '__main__':
    sys.exit(main())
