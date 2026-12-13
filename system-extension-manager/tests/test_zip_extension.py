import configparser
import hashlib
import os
import shlex
import zipfile
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lifecycle as plugins
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'sources/zip-trash'))
import zip_trash


def require_trash_support(test, root, data):
    probe = root / '.gio-trash-probe'
    probe.write_text('temporary capability probe')
    result = subprocess.run(['/usr/bin/gio', 'trash', '--', str(probe)],
                            capture_output=True, text=True)
    if result.returncode and 'Trashing on system internal mounts is not supported' in result.stderr:
        test.skipTest('GIO Trash is unsupported on this container filesystem')
    test.assertEqual(result.returncode, 0, result.stderr)
    # The probe must not change the expected number of objects in this test's Trash.
    for path in (data / 'Trash/files').glob('*'):
        path.unlink()
    for path in (data / 'Trash/info').glob('*'):
        path.unlink()


class ZipTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.trashed = []

    def run_command(self, args, **kwargs):
        if args[:2] == ['/usr/bin/gio', 'trash']:
            source = Path(args[-1])
            self.trashed.append(source)
            mock_trash = self.root / '.mock-trash'
            mock_trash.mkdir(exist_ok=True)
            shutil.move(str(source), str(mock_trash / source.name))
            return subprocess.CompletedProcess(args, 0)
        return subprocess.run(args, **kwargs)

    def test_unicode_spaces_quotes_hidden_and_empty_dirs(self):
        folder = self.root / '中文 " $ folder'
        folder.mkdir()
        (folder / '.hidden').write_bytes(b'\x00secret')
        (folder / 'empty').mkdir()
        other = self.root / '-option.txt'
        other.write_text('second')
        target = zip_trash.archive_and_trash([folder, other], self.run_command, trash_originals=True)
        self.assertTrue(target.is_file())
        self.assertEqual(self.trashed, [folder, other])

    def test_read_access_time_change_does_not_block_snapshot(self):
        from types import SimpleNamespace
        path = self.root / 'file'
        path.write_text('original')
        real_lstat = Path.lstat
        counter = [0]
        def lstat(chosen):
            info = real_lstat(chosen)
            counter[0] += 1
            values = {name: getattr(info, name) for name in dir(info) if name.startswith('st_')}
            values['st_atime'] += counter[0]
            return SimpleNamespace(**values)
        with patch.object(Path, 'lstat', lstat):
            self.assertEqual(zip_trash.snapshot([path]), {'file': hashlib.sha256(b'original').hexdigest()})

    def test_never_overwrites(self):
        path = self.root / 'file'
        path.write_text('original')
        (self.root / 'file.zip').write_text('keep')
        target = zip_trash.archive_and_trash([path], self.run_command, trash_originals=True)
        self.assertEqual(target.name, 'file (1).zip')
        self.assertEqual((self.root / 'file.zip').read_text(), 'keep')

    def test_zip_failure_preserves_original(self):
        path = self.root / 'file'
        path.write_text('original')
        def fail(args, **kwargs):
            raise subprocess.CalledProcessError(1, args)
        with self.assertRaises(subprocess.CalledProcessError):
            zip_trash.archive_and_trash([path], fail, trash_originals=True)
        self.assertTrue(path.exists())
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_unzip_failure_never_trashes(self):
        path = self.root / 'file'
        path.write_text('original')
        def fail(args, **kwargs):
            if args[0] == '/usr/bin/unzip':
                raise subprocess.CalledProcessError(1, args)
            return self.run_command(args, **kwargs)
        with self.assertRaises(subprocess.CalledProcessError):
            zip_trash.archive_and_trash([path], fail, trash_originals=True)
        self.assertEqual(self.trashed, [])
        self.assertTrue(path.exists())

    def test_changed_source_never_trashes(self):
        path = self.root / 'file'
        path.write_text('original')
        def mutate(args, **kwargs):
            result = self.run_command(args, **kwargs)
            if args[0] == '/usr/bin/unzip':
                path.write_text('changed')
            return result
        with self.assertRaises(ValueError):
            zip_trash.archive_and_trash([path], mutate, trash_originals=True)
        self.assertEqual(self.trashed, [])

    def test_symbolic_link_is_stored_without_reading_target(self):
        import os
        import stat
        import zipfile
        target = self.root / 'target'
        target.write_text('target must stay intact')
        link = self.root / 'link'
        link.symlink_to('target')
        archive = zip_trash.archive_and_trash([link], self.run_command, trash_originals=True)
        with zipfile.ZipFile(archive) as zipped:
            entry = zipped.infolist()[0]
            self.assertTrue(stat.S_ISLNK(entry.external_attr >> 16))
            self.assertEqual(zipped.read(entry), b'target')
            self.assertEqual(len(zipped.infolist()), 1)
        restored = self.root / 'restored'
        restored.mkdir()
        subprocess.run(['/usr/bin/unzip', '-qq', str(archive), '-d', str(restored)], check=True)
        self.assertTrue((restored / 'link').is_symlink())
        self.assertEqual(os.readlink(restored / 'link'), 'target')
        self.assertEqual(self.trashed, [link])
        self.assertEqual(target.read_text(), 'target must stay intact')

    def test_dangling_link_is_supported(self):
        import zipfile
        link = self.root / 'missing-link'
        link.symlink_to('missing-target')
        archive = zip_trash.archive_and_trash([link], self.run_command, trash_originals=True)
        with zipfile.ZipFile(archive) as zipped:
            self.assertEqual(zipped.read(zipped.infolist()[0]), b'missing-target')
        self.assertEqual(self.trashed, [link])

    def test_directory_and_circular_links_are_not_traversed(self):
        import zipfile
        folder = self.root / 'folder'
        folder.mkdir()
        (folder / 'cycle').symlink_to('.')
        (folder / 'external').symlink_to('/etc')
        archive = zip_trash.archive_and_trash([folder], self.run_command, trash_originals=True)
        with zipfile.ZipFile(archive) as zipped:
            self.assertEqual(len(zipped.infolist()), 3)
            links = {entry.filename.removeprefix('./'): zipped.read(entry)
                     for entry in zipped.infolist() if not entry.is_dir()}
            self.assertEqual(links, {'folder/cycle': b'.', 'folder/external': b'/etc'})

    def test_change_after_first_trash_preserves_remaining_file(self):
        first = self.root / 'one'
        second = self.root / 'two'
        first.write_text('first')
        second.write_text('second')
        def write_late(args, **kwargs):
            result = self.run_command(args, **kwargs)
            if args[:2] == ['/usr/bin/gio', 'trash'] and Path(args[-1]) == first:
                second.write_text('newer data')
            return result
        with self.assertRaisesRegex(RuntimeError, 'partially complete'):
            zip_trash.archive_and_trash([first, second], write_late, trash_originals=True)
        self.assertFalse(first.exists())
        self.assertEqual(second.read_text(), 'newer data')
        self.assertEqual(self.trashed, [first])
        self.assertTrue((self.root / 'Archive.zip').exists())

    def test_changed_link_is_not_trashed(self):
        link = self.root / 'link'
        link.symlink_to('first')
        def mutate(args, **kwargs):
            result = self.run_command(args, **kwargs)
            if args[0] == '/usr/bin/unzip':
                link.unlink()
                link.symlink_to('second')
            return result
        with self.assertRaises(ValueError):
            zip_trash.archive_and_trash([link], mutate, trash_originals=True)
        self.assertEqual(self.trashed, [])
        self.assertEqual(str(link.readlink()), 'second')

    @unittest.skipUnless(Path('/usr/bin/gio').exists(), 'GIO is unavailable')
    def test_real_trash_moves_only_symbolic_link(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'data'
            data.mkdir()
            target = self.root / 'target'
            target.write_text('preserved')
            link = self.root / 'link'
            link.symlink_to('target')
            with patch.dict(os.environ, {'XDG_DATA_HOME': str(data)}):
                require_trash_support(self, link.parent, data)
                archive = zip_trash.archive_and_trash([link], trash_originals=True)
            self.assertFalse(link.is_symlink())
            self.assertEqual(target.read_text(), 'preserved')
            self.assertTrue(archive.is_file())
            trashed = list((data / 'Trash/files').iterdir())
            self.assertEqual(len(trashed), 1)
            self.assertTrue(trashed[0].is_symlink())
            self.assertEqual(os.readlink(trashed[0]), 'target')

    def test_trash_failure_keeps_verified_zip(self):
        path = self.root / 'file'
        path.write_text('original')
        def fail(args, **kwargs):
            if args[0] == '/usr/bin/gio':
                raise subprocess.CalledProcessError(1, args)
            return self.run_command(args, **kwargs)
        with self.assertRaisesRegex(RuntimeError, 'ZIP saved'):
            zip_trash.archive_and_trash([path], fail, trash_originals=True)
        self.assertTrue((self.root / 'file.zip').is_file())
        self.assertTrue(path.exists())


class NemoActionTests(unittest.TestCase):
    def packaged_action(self, destination):
        # Test what is actually shipped, not an independently constructed command.
        item = plugins.plugin('zip-trash')
        package = Path(plugins.ROOT) / item['deb']
        subprocess.run(['dpkg-deb', '-x', str(package), str(destination)], check=True)
        action = destination / 'usr/share/nemo/actions/mint-toolbox-zip-trash.nemo_action'
        source = Path(zip_trash.__file__).parent / 'zip-trash.nemo_action'
        self.assertEqual(action.read_bytes(), source.read_bytes())
        launcher = destination / 'usr/bin/mint-toolbox-zip-trash'
        self.assertEqual(launcher.read_bytes(), Path(zip_trash.__file__).read_bytes())
        config = configparser.ConfigParser(interpolation=None)
        config.read(action)
        entry = config['Nemo Action']
        self.assertEqual(entry['Name'], 'Compress to ZIP and delete')
        command = shlex.split(entry['Exec'])
        self.assertEqual(command[0], '/usr/bin/mint-toolbox-zip-trash')
        self.assertEqual(command[-1], '%F')
        self.assertIn('--gui', command)
        self.assertIn('--trash-originals', command)
        return command[:-1]

    def test_packaged_nemo_action_cancel_keeps_originals_and_creates_no_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            command = self.packaged_action(root / 'package')
            source = root / 'original.txt'
            source.write_text('keep me')
            with patch.object(sys, 'argv', command + [str(source)]), \
                 patch('tkinter.Tk'), patch('tkinter.messagebox.askyesno', return_value=False), \
                 patch.object(zip_trash, 'run_operation_window') as window:
                self.assertEqual(zip_trash.main(), 0)
            window.assert_not_called()
            self.assertEqual(source.read_text(), 'keep me')
            self.assertFalse((root / 'original.txt.zip').exists())

    @unittest.skipUnless(Path('/usr/bin/gio').exists(), 'GIO unavailable')
    def test_packaged_nemo_action_confirm_moves_real_files_to_trash(self):
        # Use a home-filesystem fixture so GIO can use XDG_DATA_HOME/Trash.
        with tempfile.TemporaryDirectory(dir=Path.home()) as tmp:
            root = Path(tmp)
            command = self.packaged_action(root / 'package')
            data = root / 'data'
            data.mkdir()
            folder = root / 'folder with spaces'
            folder.mkdir()
            (folder / '.hidden').write_bytes(b'original bytes')
            second = root / '-second.txt'
            second.write_bytes(b'other bytes')
            def run_window(title, operation):
                log = Mock()
                log.run = subprocess.run
                target = operation(log)
                self.assertEqual(target, root / 'Archive.zip')
                return 0
            with patch.dict(os.environ, {'XDG_DATA_HOME': str(data)}):
                require_trash_support(self, root, data)
                with patch.object(sys, 'argv', command + [str(folder), str(second)]), \
                     patch('tkinter.Tk'), patch('tkinter.messagebox.askyesno', return_value=True) as confirm, \
                     patch.object(zip_trash, 'run_operation_window', side_effect=run_window):
                    self.assertEqual(zip_trash.main(), 0)
            self.assertIn('system Trash', confirm.call_args.args[1])
            self.assertFalse(folder.exists())
            self.assertFalse(second.exists())
            with zipfile.ZipFile(root / 'Archive.zip') as archive:
                self.assertIsNone(archive.testzip())
                names = {name.removeprefix('./'): name for name in archive.namelist()}
                self.assertEqual(archive.read(names[folder.name + '/.hidden']), b'original bytes')
                self.assertEqual(archive.read(names[second.name]), b'other bytes')
            self.assertEqual((data / 'Trash/files' / folder.name / '.hidden').read_bytes(), b'original bytes')
            self.assertEqual((data / 'Trash/files' / second.name).read_bytes(), b'other bytes')


class ManagerTests(unittest.TestCase):
    def test_real_bundled_deb_metadata_and_hash(self):
        args = plugins.command('zip-trash', True)
        self.assertIn('/usr/bin/python3', args)
        self.assertIn('-I', args)
        self.assertIn('O_NOFOLLOW', args[args.index('-c') + 1])
        self.assertTrue(args[-1].endswith('.deb'))
        self.assertEqual(plugins.command('zip-trash', False)[-1], 'mint-toolbox-extension-zip-trash')

    def test_tampered_deb_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'bad.deb').write_text('bad')
            item = dict(plugins.plugin('zip-trash'), deb='bad.deb', sha256='0' * 64)
            with patch.object(plugins, 'ROOT', root), patch.object(plugins, 'plugin', return_value=item):
                with self.assertRaisesRegex(ValueError, 'checksum verification failed'):
                    plugins.command('zip-trash', True)

    def test_success_requires_readback(self):
        with patch.object(plugins, 'command', return_value=['/usr/bin/apt-get', 'install', 'test']), \
             patch.object(plugins, 'package_status', return_value=('absent', None)), \
             patch.object(plugins.OperationLog, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')):
            with self.assertRaisesRegex(RuntimeError, 'readback'):
                plugins.change('zip-trash', True)
            self.assertIsNone(plugins.change('zip-trash', False))

    def test_incomplete_install_is_not_disabled(self):
        with patch.object(plugins, 'command', return_value=['/usr/bin/apt-get', 'install', 'test']), \
             patch.object(plugins, 'package_status', return_value=('install ok unpacked', '0.4.0')), \
             patch.object(plugins.OperationLog, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')):
            self.assertIn('Incomplete', plugins.state_text('test'))
            with self.assertRaises(RuntimeError):
                plugins.change('zip-trash', False)

    @unittest.skipUnless(Path('/usr/bin/gio').exists(), 'GIO is unavailable')
    def test_real_trash_roundtrip(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / 'data'
            data.mkdir()
            source = root / 'original.txt'
            source.write_text('recoverable')
            with patch.dict(os.environ, {'XDG_DATA_HOME': str(data)}):
                require_trash_support(self, root, data)
                archive = zip_trash.archive_and_trash([source], trash_originals=True)
            self.assertFalse(source.exists())
            self.assertTrue(archive.exists())
            trashed = list((data / 'Trash/files').iterdir())
            self.assertEqual(len(trashed), 1)
            self.assertEqual(trashed[0].read_text(), 'recoverable')

    def test_cancelled_install_is_failure(self):
        with patch.object(plugins, 'command', return_value=['/usr/bin/apt-get', 'install', 'test']), \
             patch.object(plugins, 'package_status', return_value=('absent', None)), \
             patch.object(plugins.OperationLog, 'run', return_value=subprocess.CompletedProcess([], 126, '', 'cancelled')):
            with self.assertRaises(RuntimeError):
                plugins.change('zip-trash', True)


if __name__ == '__main__':
    unittest.main()
