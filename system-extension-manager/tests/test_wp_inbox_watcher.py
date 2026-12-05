"""Exercise the installed watcher launcher with a temporary inbox and a WP-CLI fixture."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'sources/wp-inbox-watcher'))
import settings


class InboxWatcherTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.inbox = self.base / 'test inbox'
        self.inbox.mkdir()
        self.env = dict(os.environ, XDG_CONFIG_HOME=str(self.base / 'config'),
                        XDG_STATE_HOME=str(self.base / 'state'))
        env = patch.dict(os.environ, self.env)
        env.start()
        self.addCleanup(env.stop)

    def test_login_settings_and_legacy_entry(self):
        values = {'directory': str(self.inbox), 'delay': '12'}
        self.assertFalse(settings.startup_enabled())
        settings.save_settings(values, True)
        self.assertEqual(settings.read_settings()['delay'], 12)
        self.assertIn('TryExec=/usr/bin/wp-inbox-watcher', settings.startup_path().read_text())
        settings.save_settings(values, False)
        self.assertFalse(settings.startup_path().exists())
        old = settings.startup_path().with_name('old.desktop')
        old.write_text('[Desktop Entry]\nExec=python3 /tmp/wp_inbox_watcher.py /tmp/outbox\n')
        with self.assertRaisesRegex(ValueError, '停用旧监视器'):
            settings.save_settings(values, True)
        self.assertFalse(settings.startup_path().exists())
        self.assertTrue(old.exists())

    def test_process_check_finds_legacy_path_and_clears_after_exit(self):
        old_script = self.base / "wp_inbox_watcher.py"
        old_script.write_text("import time\ntime.sleep(20)\n")
        other_inbox = self.base / "other"
        other_inbox.mkdir()
        old = subprocess.Popen([sys.executable, old_script, "--no-gui", "--wp-path",
                                other_inbox, self.inbox.name], cwd=self.base)
        try:
            with settings.watch_lock(other_inbox):
                self.assertTrue(settings.watcher_busy(other_inbox))
            self.assertFalse(settings.watcher_busy(other_inbox))
            matched, unknown = settings.legacy_processes(self.inbox)
            self.assertIn(old.pid, matched)
            self.assertNotIn(old.pid, unknown)
            self.assertTrue(any(str(old.pid) in problem for problem in settings.process_conflicts(self.inbox)))
            with self.assertRaisesRegex(ValueError, str(old.pid)):
                with settings.watch_lock(self.inbox):
                    self.fail("Allowed the duplicate watchdog")
            self.assertNotIn(old.pid, settings.legacy_processes(other_inbox)[0])
        finally:
            old.terminate()
            old.wait(timeout=4)
        self.assertFalse(settings.process_conflicts(self.inbox))

    def test_packaged_login_worker_uploads_and_blocks_a_duplicate(self):
        unpacked = self.base / 'unpacked'
        subprocess.run(['/usr/bin/dpkg-deb', '-x',
                        ROOT / 'packages/wp-inbox-watcher_0.1.1_all.deb', unpacked], check=True)
        launcher = unpacked / 'usr/bin/wp-inbox-watcher'
        site = self.base / 'site'
        site.mkdir()
        (site / 'wp-load.php').touch()
        binary = self.base / 'fake-wp'
        binary.write_text("""#!/usr/bin/python3
from pathlib import Path
import sys

args = sys.argv[2:]
content = Path(__file__).with_name('post.html')
if args[:2] == ['core', 'is-installed']:
    pass
elif args[:2] == ['post', 'list']:
    print('[]')
elif args[:2] == ['post', 'create']:
    print('17')
elif args[:2] == ['media', 'import']:
    print('28')
elif args[0] == 'eval':
    print('https://example.test/uploads/fixture.txt')
elif args[-1] == '--field=post_parent':
    print('17')
elif args[-1] == '--field=post_content':
    print(content.read_text() if content.exists() else '')
elif args[0] == 'eval-file':
    content.write_text(Path(args[-1]).read_text())
    print('17')
else:
    raise SystemExit('Unexpected fixture command: ' + repr(args))
""", encoding='utf-8')
        binary.chmod(0o755)
        values = {'directory': str(self.inbox), 'delay': 0, 'wp': str(binary), 'wp_path': str(site)}
        data = 'local integration test\n'
        (self.inbox / 'fixture.txt').write_text(data)
        settings.save_settings(values, True)
        process = subprocess.Popen([launcher, '--autostart'], env=self.env)
        try:
            archived = []
            for _ in range(140):
                archived = list((self.inbox / 'trash').glob('*/fixture.txt'))
                if archived or process.poll() is not None:
                    break
                time.sleep(0.1)
            log = settings.state_log().read_text()
            self.assertEqual(len(archived), 1, log)
            self.assertEqual(archived[0].read_text(), data)
            receipt = next((self.inbox / 'work/jobs').glob('*.json'))
            self.assertEqual(json.loads(receipt.read_text())['status'], 'done')
            self.assertIn('https://example.test/uploads/fixture.txt',
                          (self.base / 'post.html').read_text())
            duplicate = subprocess.run([launcher, '--autostart'], env=self.env, timeout=6)
            self.assertEqual(duplicate.returncode, 1)
            self.assertIn('该目录已有监视器', settings.state_log().read_text())
            settings.save_settings(values, False)
            self.assertEqual(subprocess.run([launcher, '--autostart'], env=self.env, timeout=3).returncode, 0)
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=10)
