import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import lifecycle
import manager


class CatalogTests(unittest.TestCase):
    def test_bundled_tools_and_artifacts(self):
        import hashlib
        rows = lifecycle.plugins()
        self.assertEqual({row['id'] for row in rows}, {'zip-trash', 'anki-time-travel', 'homebackup', 'link-provider', 'wp-inbox-watcher', 'security-updates', 'launcheronos-daily-log', 'thunderbird-task-bulk-edit', 'thunderbird-task-planner', 'thunderbird-taskfix', 'html-file-preview'})
        for row in rows:
            if row.get('kind') == 'thunderbird-xpi':
                from zipfile import ZipFile
                with ZipFile(lifecycle.bundled_addon(row)) as archive:
                    manifest = json.loads(archive.read('manifest.json'))
                self.assertEqual(manifest['version'], row['version'])
                continue
            if row.get('kind') == 'wordpress-zip':
                from zipfile import ZipFile
                with ZipFile(lifecycle.bundled_addon(row)) as archive:
                    plugin = archive.read(f'{row["id"]}/{row["id"]}.php').decode()
                self.assertIn('Version: ' + row['version'], plugin)
                continue
            if row.get('kind') == 'portable':
                self.assertEqual(row['id'], 'security-updates')
                self.assertNotIn('deb', row)
                self.assertNotIn('package', row)
                self.assertNotIn('source', row)
                self.assertTrue(lifecycle.portable_script(row).is_file())
                continue
            deb = lifecycle.bundled_deb(row)
            info = lifecycle.verify_deb(row, deb)
            self.assertEqual(info['Package'], row['package'])
            for name, sha in row['source']['files'].items():
                self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), sha)
        self.assertEqual(lifecycle.plugin('anki-time-travel')['launch'], ['/usr/bin/anki-time-travel', '--gui'])

    def test_native_wordpress_zip_does_not_use_system_package_management(self):
        from admin_session import AdminSession
        from zipfile import ZipFile
        row = lifecycle.plugin('launcheronos-daily-log')
        self.assertEqual(row['kind'], 'wordpress-zip')
        self.assertEqual(row['version'], '1.0.3')
        self.assertFalse({'package', 'deb', 'source'} & row.keys())
        self.assertEqual(lifecycle.open_label(row), 'Show ZIP')
        path = lifecycle.bundled_addon(row)
        with ZipFile(path) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(archive.read('launcheronos-daily-log/launcheronos-daily-log.php'),
                             (path.parent / 'launcheronos-daily-log.php').read_bytes())
        self.assertNotIn(row['id'], AdminSession(lifecycle.plugins(), '').catalog)
        with patch.object(lifecycle, 'package_status', side_effect=AssertionError('No dpkg for native archives')):
            state = lifecycle.extension_state(row)
            self.assertEqual(state['state'], 'Ready (install in WordPress)')
            self.assertIsNone(state['installed'])
            self.assertFalse(state['install'] or state['remove'] or state['update'])
            self.assertEqual(lifecycle.launch_command(row['id']), ['/usr/bin/xdg-open', str(path.parent)])
            for enable in (True, False):
                with self.assertRaisesRegex(ValueError, 'host application'):
                    lifecycle.command(row['id'], enable)
                with self.assertRaisesRegex(ValueError, 'host application'):
                    lifecycle.change(row['id'], enable, Mock())
        self.assertEqual(lifecycle.plugin('thunderbird-task-planner')['version'], '0.1.39')

    def test_portable_security_updates_never_installs_a_package(self):
        row = lifecycle.plugin('security-updates')
        self.assertEqual(row['kind'], 'portable')
        self.assertEqual(lifecycle.extension_state(row)['state'], 'Ready (no installation required)')
        self.assertNotIn('package', row)
        self.assertNotIn('deb', row)
        for fn in (
            lambda: lifecycle.command('security-updates', True),
            lambda: lifecycle.command('security-updates', False),
            lambda: lifecycle.change('security-updates', True, Mock()),
            lambda: lifecycle.change('security-updates', False, Mock()),
        ):
            with self.assertRaisesRegex(ValueError, 'Portable tools'):
                fn()

    def test_portable_open_starts_terminal_without_dpkg_or_apt(self):
        with (
            patch.object(lifecycle.shutil, 'which', side_effect=lambda name: '/usr/bin/x-terminal-emulator' if name == 'x-terminal-emulator' else None),
            patch.object(lifecycle.subprocess, 'Popen') as popen,
            patch.object(lifecycle, 'package_status', side_effect=AssertionError('dpkg should not be checked')),
            patch.object(lifecycle, 'command', side_effect=AssertionError('apt should not be launched')),
        ):
            args = lifecycle.launch_command('security-updates')
            self.assertEqual(args[:2], ['/usr/bin/x-terminal-emulator', '-e'])
            self.assertEqual(args[-1], '--interactive')
            log = Mock()
            lifecycle.open_extension('security-updates', log)
            popen.assert_called_once()
            self.assertNotIn('/usr/bin/apt-get', ' '.join(popen.call_args.args[0]))

    def test_homebackup_gui_package_is_bundled_and_status_needs_no_root(self):
        import tempfile
        item = lifecycle.plugin('homebackup')
        self.assertEqual(item['launch'], ['/usr/bin/homebackup-ext', 'gui'])
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(['dpkg-deb', '-x', str(lifecycle.bundled_deb(item)), tmp], check=True)
            base = Path(tmp)
            client = (base/'usr/bin/homebackup-ext').read_text()
            admin = (base/'usr/lib/mint-homebackup-extension/admin').read_text()
            desktop = (base/'usr/share/applications/mint-homebackup-extension.desktop').read_text()
            self.assertIn("cmd=${1:-gui}", client)
            self.assertIn('status) "$ADMIN" status', client)
            self.assertLess(admin.index('  status)'), admin.index("[[ $(id -u) == 0 ]]") )
            self.assertIn('检查通过：归档结构正常', admin)
            self.assertIn('check --archives-only --verify-data', admin)
            self.assertIn('Terminal=false', desktop)
            self.assertIn('Exec=homebackup-ext gui', desktop)
            self.assertTrue((base/'usr/lib/mint-homebackup-extension/gui.py').exists())
            safe = base/'usr/lib/mint-homebackup-extension/safe_lock.py'
            self.assertTrue(safe.is_file(), 'Released HomeBackUp deb must include safe root lock helper')
            self.assertIn('os.O_NOFOLLOW', safe.read_text())
            runner = (base/'usr/lib/mint-homebackup-extension/run-backup').read_text()
            self.assertIn('/usr/lib/mint-homebackup-extension/safe_lock.py', runner)
            self.assertNotIn('exec 8>/run/lock/homebackup-monthly.lock', runner)
            backup = (base/'usr/lib/mint-homebackup-extension/backup.sh').read_text()
            self.assertNotIn('exec 9>"$TARGET/.mint-recovery.lock"', backup)

    def test_anki_enabled_by_its_actual_package_state(self):
        result = subprocess.CompletedProcess([], 0, 'install ok installed\n0.1.3', '')
        with patch.object(lifecycle.subprocess, 'run', return_value=result):
            self.assertEqual(lifecycle.state_text('anki-time-travel'), 'Enabled: 0.1.3')

    def test_link_provider_has_independent_window_and_opt_in_protocol(self):
        item = lifecycle.plugin('link-provider')
        self.assertEqual(item['launch'], ['/usr/bin/link-provider'])
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            deb = lifecycle.bundled_deb(item)
            subprocess.run(['dpkg-deb', '-x', str(deb), str(base)], check=True)
            launcher = base / 'usr/bin/link-provider'
            menu = (base / 'usr/share/applications/mint-link-provider.desktop').read_text()
            self.assertIn('Exec=/usr/bin/link-provider\n', menu)
            self.assertIn('Terminal=false\n', menu)
            self.assertNotIn('MimeType=', menu)
            self.assertTrue((launcher.resolve().parent / 'link_provider_gui.py').is_file())
            self.assertEqual(subprocess.check_output([launcher, '--version'], text=True).strip(),
                             'Link Provider ' + item['version'])
            rejected = subprocess.run([launcher, 'add-app', 'admin', 'sudo', 'id'],
                                      env={**os.environ, 'XDG_CONFIG_HOME': str(base / 'config')},
                                      text=True, capture_output=True)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn('sudo are blocked', rejected.stderr)

    def test_install_and_remove_only_selected_extension_with_readback(self):
        args = lifecycle.command('anki-time-travel', True)
        self.assertTrue(args[-1].endswith('anki-time-travel_0.1.6_all.deb'))
        log = Mock()
        log.run.return_value = subprocess.CompletedProcess([], 0, '', '')
        with patch.object(lifecycle, 'command', return_value=args), \
             patch.object(lifecycle, 'package_status', side_effect=[('absent', None), ('install ok installed', '0.1.6')]):
            self.assertEqual(lifecycle.change('anki-time-travel', True, log), '0.1.6')
        self.assertEqual(log.run.call_count, 2)
        removal = lifecycle.command('anki-time-travel', False)
        self.assertEqual(removal[-1], 'anki-time-travel')
        with patch.object(lifecycle, 'command', return_value=removal), \
             patch.object(lifecycle, 'package_status', return_value=('absent', None)):
            lifecycle.change('anki-time-travel', False, log)

    def test_watcher_install_and_uninstall_sync_desktop_login_entry(self):
        log = Mock()
        log.run.return_value = subprocess.CompletedProcess([], 0, '', '')
        installed = ('install ok installed', lifecycle.plugin('wp-inbox-watcher')['version'])
        absent = ('absent', None)
        with tempfile.TemporaryDirectory() as config, \
             patch.dict(os.environ, {'XDG_CONFIG_HOME': config}), \
             patch.object(lifecycle.os, 'geteuid', return_value=1000), \
             patch.object(lifecycle, 'command', return_value=['apt-get']):
            entry = Path(config) / 'autostart/wp-inbox-watcher.desktop'
            with patch.object(lifecycle, 'package_status', side_effect=[absent, absent]):
                with self.assertRaisesRegex(RuntimeError, 'readback'):
                    lifecycle.change('wp-inbox-watcher', True, log)
            self.assertFalse(entry.exists())

            with patch.object(lifecycle, 'package_status', side_effect=[absent, installed]):
                lifecycle.change('wp-inbox-watcher', True, log)
            original = entry.read_text()
            self.assertIn('Exec=/usr/bin/wp-inbox-watcher --desktop-outbox\n', original)
            self.assertIn('X-GNOME-Autostart-Delay=0\n', original)

            disabled = original.replace('Autostart-enabled=true', 'Autostart-enabled=false')
            entry.write_text(disabled)
            with patch.object(lifecycle, 'package_status', return_value=installed):
                lifecycle.change('wp-inbox-watcher', True, log)
            self.assertEqual(entry.read_text(), disabled)

            with patch.object(lifecycle, 'package_status', side_effect=[installed, absent]):
                lifecycle.change('wp-inbox-watcher', False, log)
            self.assertFalse(entry.exists())

            entry.write_text('[Desktop Entry]\nName=User startup item\n')
            with patch.object(lifecycle, 'package_status', return_value=absent):
                lifecycle.change('wp-inbox-watcher', False, log)
            self.assertIn('User startup item', entry.read_text())

    def test_failed_readback_is_not_success(self):
        log = Mock()
        log.run.return_value = subprocess.CompletedProcess([], 0, '', '')
        with patch.object(lifecycle, 'command', return_value=['/usr/bin/apt-get', 'install', 'test']), \
             patch.object(lifecycle, 'package_status', return_value=('absent', None)):
            with self.assertRaisesRegex(RuntimeError, 'readback'):
                lifecycle.change('anki-time-travel', True, log)

    def test_open_requires_an_installed_extension(self):
        with patch.object(lifecycle, 'installed_version', return_value=None):
            with self.assertRaisesRegex(ValueError, 'Enable / Install'):
                lifecycle.launch_command('anki-time-travel')
        with patch.object(lifecycle, 'installed_version', return_value='0.1.3'), \
             patch.object(Path, 'is_file', return_value=True), patch.object(lifecycle.os, 'access', return_value=True):
            self.assertEqual(lifecycle.launch_command('anki-time-travel'), ['/usr/bin/anki-time-travel', '--gui'])

    def test_cli_install_failure_returns_an_error_without_a_traceback(self):
        with patch.object(lifecycle, 'change', side_effect=subprocess.CalledProcessError(100, ['apt-get'])):
            self.assertEqual(manager.main(['--enable', 'anki-time-travel']), 1)

    def test_cli_lists_five_tools(self):
        result = subprocess.run([sys.executable, str(ROOT / 'manager.py'), '--list'],
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('anki-time-travel\tAnki Time Travel', result.stdout)
        self.assertIn('zip-trash\tZIP and Trash', result.stdout)
        self.assertIn('homebackup\tHomeBackUp', result.stdout)
        self.assertIn('security-updates\tSecurity Updates', result.stdout)
        self.assertIn('link-provider\tLink Provider', result.stdout)

    def test_source_runs_without_installing_or_packaging_manager(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / 'source'
            shutil.copytree(ROOT, app, ignore=shutil.ignore_patterns('dist', '__pycache__'))
            for command in (['bash', str(app / 'run.sh'), '--list'],
                            [sys.executable, str(app / 'build.py')]):
                result = subprocess.run(command, cwd=tmp, capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((app / 'dist').exists())
            self.assertFalse(list(app.glob('system-extension-manager*.deb')))
            self.assertEqual(len(list((app / 'packages').glob('*.deb'))), 5)

    def test_manager_packaging_requires_explicit_cli_request(self):
        with patch.object(lifecycle, 'build_manager_package') as build:
            self.assertEqual(manager.main(['--list']), 0)
            build.assert_not_called()
            self.assertEqual(manager.main(['--build-package', '--output-dir', '/tmp/optional-package']), 0)
            build.assert_called_once_with(Path('/tmp/optional-package'))

    def test_all_source_recipes_build_as_regular_user(self):
        code = '''import lifecycle
from execution import OperationLog
import os
assert os.geteuid() != 0
log = OperationLog('source recipe verification', lambda line: None)
for row in lifecycle.plugins():
    if row.get('kind') in ('portable', 'thunderbird-xpi', 'wordpress-zip'):
        continue
    artifact = lifecycle.build_source(row, log)
    assert artifact.is_file()
log.close()
print('ALL_RECIPES_OK')
'''
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            root.chmod(0o777)
            # Use a readable staged source snapshot independent of host workspace permissions.
            import shutil
            for name in ['lifecycle.py', 'execution.py', 'extensions.json', 'sources']:
                src, dst = ROOT / name, root / name
                if src.is_dir():
                    shutil.copytree(src, dst, ignore=shutil.ignore_patterns('__pycache__'))
                else:
                    shutil.copyfile(src, dst)
            opts = dict(user=65534, group=65534, extra_groups=[]) if os.geteuid() == 0 else {}
            try:
                result = subprocess.run([sys.executable, '-c', code], cwd=root,
                    env={**os.environ, 'XDG_STATE_HOME': str(root / 'state'), 'XDG_CACHE_HOME': str(root / 'cache')},
                    capture_output=True, text=True, timeout=30, **opts)
            except PermissionError:
                if os.geteuid() != 0:
                    raise
                self.skipTest('Host cannot switch from root; CI runs as a regular user')
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('ALL_RECIPES_OK', result.stdout)


@unittest.skipUnless(os.environ.get('DISPLAY'), 'requires a graphical environment')
class ManagerGuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._notice_dir = tempfile.TemporaryDirectory()
        cls._notice_env = patch.dict(os.environ, {'XDG_STATE_HOME': cls._notice_dir.name})
        cls._notice_env.start()
        receipt = lifecycle.safety_notice_path()
        receipt.parent.mkdir(parents=True)
        receipt.write_text('acknowledged\n', encoding='utf-8')

    @classmethod
    def tearDownClass(cls):
        cls._notice_env.stop()
        cls._notice_dir.cleanup()

    def test_resize_keeps_actions_and_logs_visible(self):
        import tkinter as tk
        from tkinter import ttk

        def descendants(widget):
            for child in widget.winfo_children():
                yield child
                yield from descendants(child)

        def assert_visible(widget, window):
            self.assertTrue(widget.winfo_ismapped(), str(widget))
            self.assertGreater(widget.winfo_height(), 1, str(widget))
            self.assertLessEqual(widget.winfo_rootx() + widget.winfo_width(),
                                 window.winfo_rootx() + window.winfo_width(), str(widget))
            self.assertLessEqual(widget.winfo_rooty() + widget.winfo_height(),
                                 window.winfo_rooty() + window.winfo_height(), str(widget))

        parent = tk.Tk()
        self.addCleanup(parent.destroy)
        parent.withdraw()
        with patch.object(lifecycle, 'package_status', return_value=('absent', None)):
            window = lifecycle.show_gui(parent)
        widgets = list(descendants(window))
        tree = next(w for w in widgets if isinstance(w, ttk.Treeview))
        tree.selection_set('security-updates')
        tree.event_generate('<<TreeviewSelect>>')
        buttons = {w.cget('text'): w for w in widgets if isinstance(w, ttk.Button)}
        for width, height, wrapped in [(560, 520, True), (1100, 760, False), (640, 520, True)]:
            with self.subTest(width=width, height=height):
                window.geometry(f'{width}x{height}')
                parent.update()
                for widget in [tree, *buttons.values(), next(w for w in widgets if isinstance(w, tk.Text))]:
                    assert_visible(widget, window)
                self.assertEqual(buttons['Update All'].winfo_rooty() > buttons['Update'].winfo_rooty(), wrapped)
                self.assertEqual(tree.xview()[1] < 1.0, wrapped)
                texts = [str(w.cget('text')) for w in widgets if isinstance(w, ttk.Label)]
                self.assertFalse(any('Mint Toolbox' in text for text in texts))
                self.assertFalse(any(text.startswith('WARNING: Installed') for text in texts))

        buttons['Log History...'].invoke()
        history = window.children['log_history']
        history.geometry('600x360')
        parent.update()
        for widget in descendants(history):
            if isinstance(widget, (ttk.Button, ttk.Treeview, tk.Text)):
                assert_visible(widget, history)

    def test_portable_security_row_has_run_only(self):
        import tkinter as tk
        from tkinter import ttk
        parent = tk.Tk()
        parent.withdraw()
        with (
            patch.object(lifecycle, 'package_status', return_value=('absent', None)),
            patch.object(lifecycle, 'open_extension') as opened,
        ):
            window = lifecycle.show_gui(parent)
            def descendants(widget):
                for child in widget.winfo_children():
                    yield child
                    yield from descendants(child)
            tree = next(w for w in descendants(window) if isinstance(w, ttk.Treeview))
            tree.selection_set('security-updates')
            tree.event_generate('<<TreeviewSelect>>')
            parent.update()
            buttons = {w.cget('text'): w for w in descendants(window) if isinstance(w, ttk.Button)}
            self.assertEqual(str(buttons['Run in Terminal'].cget('state')), 'normal')
            labels = [str(w.cget('text')) for w in descendants(window) if isinstance(w, ttk.Label)]
            self.assertFalse(any('Mint Toolbox' in text for text in labels))
            for label in ('Enable / Install', 'Disable / Uninstall', 'Update', 'Build from source...'):
                self.assertEqual(str(buttons[label].cget('state')), 'disabled', label)
            buttons['Run in Terminal'].invoke()
            parent.after(500, parent.quit)
            parent.mainloop()
            opened.assert_called_once()
            window.destroy()
        parent.destroy()

    def test_real_anki_row_has_install_remove_open_and_live_launch_log(self):
        import tkinter as tk
        from tkinter import ttk
        parent = tk.Tk()
        parent.withdraw()
        errors = []
        with patch.object(lifecycle, 'package_status', side_effect=lambda package, *args: ('install ok installed', '0.1.3') if package == 'anki-time-travel' else ('absent', None)), \
             patch.object(lifecycle, 'launch_command', return_value=['/bin/true']):
            window = lifecycle.show_gui(parent)
            def descendants(widget):
                for child in widget.winfo_children():
                    yield child
                    yield from descendants(child)
            tree = next(w for w in descendants(window) if isinstance(w, ttk.Treeview))
            self.assertEqual(set(tree.get_children()), {'zip-trash', 'anki-time-travel', 'homebackup', 'link-provider', 'wp-inbox-watcher', 'security-updates', 'launcheronos-daily-log', 'thunderbird-task-bulk-edit', 'thunderbird-task-planner', 'thunderbird-taskfix', 'html-file-preview'})
            tree.selection_set('anki-time-travel')
            tree.event_generate('<<TreeviewSelect>>')
            parent.update()
            buttons = {w.cget('text'): w for w in descendants(window) if isinstance(w, ttk.Button)}
            for text in ['Enable / Install', 'Disable / Uninstall', 'Build from source...', 'Open', 'Build Package...']:
                self.assertIn(text, buttons)
            with patch('native_dialogs.askdirectory', return_value=''), patch.object(lifecycle, 'build_manager_package') as build:
                buttons['Build Package...'].invoke()
                build.assert_not_called()
            self.assertEqual(str(buttons['Open'].cget('state')), 'normal')
            labels = [str(w.cget('text')) for w in descendants(window) if isinstance(w, ttk.Label)]
            self.assertFalse(any('Mint Toolbox' in text for text in labels))
            buttons['Open'].invoke()
            def check():
                try:
                    texts = [w.get('1.0', 'end') for w in descendants(window) if isinstance(w, tk.Text)]
                    self.assertTrue(any('/bin/true' in text and 'Exit code: 0' in text for text in texts))
                    self.assertEqual(window.title(), 'System Extension Manager')
                except Exception as exc:
                    errors.append(exc)
                finally:
                    parent.quit()
            parent.after(800, check)
            parent.mainloop()
            window.destroy()
        parent.destroy()
        if errors:
            raise errors[0]


if __name__ == '__main__':
    unittest.main()
