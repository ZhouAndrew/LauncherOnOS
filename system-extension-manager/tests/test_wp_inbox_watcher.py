import datetime as dt
import fcntl
import importlib.util
import logging
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

SOURCE = Path(__file__).resolve().parents[1] / 'sources/wp-inbox-watcher/wp_inbox_watcher.py'
SPEC = importlib.util.spec_from_file_location('wp_inbox_watcher', SOURCE)
watcher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(watcher)

DAY = dt.datetime(2026, 12, 6)
EXACT = 'December 6  Sunday  2026'
VARIANT = 'December 6 Sunday 2026'


class PostSelectionTests(unittest.TestCase):
    def setUp(self):
        self.log = logging.getLogger('test-wordpress-inbox-watcher')

    def test_title_match_precedes_status_and_id(self):
        posts = [
            {'id': 1, 'title': EXACT, 'status': 'draft'},
            {'id': 2, 'title': VARIANT, 'status': 'publish'},
            {'id': 3, 'title': 'Dec 06 Sunday 2026', 'status': 'publish'},
            {'id': 4, 'title': 'Diary: December 6 Sunday 2026', 'status': 'publish'},
            {'id': 5, 'title': EXACT, 'status': 'trash'},
        ]
        for offset, expected in enumerate((1, 2, 3, 4)):
            with self.subTest(expected=expected):
                self.assertEqual(watcher.choose_diary_post(posts[offset:], DAY, self.log), expected)
        self.assertEqual(watcher.choose_diary_post(posts, DAY, self.log, preferred_id=4), 4)

    def test_published_then_highest_id_break_ties(self):
        posts = [
            {'id': 1, 'title': EXACT, 'status': 'publish'},
            {'id': 2, 'title': EXACT, 'status': 'publish'},
            {'id': 3, 'title': EXACT, 'status': 'draft'},
        ]
        self.assertEqual(watcher.choose_diary_post(posts, DAY, self.log), 2)

    def test_both_backends_find_a_better_match_for_the_next_upload(self):
        cli = watcher.WpCliBackend('wp', '/wordpress', self.log)
        rest = watcher.RestBackend('https://example.com', 'tester', 'test', self.log)
        cli.call = Mock(side_effect=[
            '[{"ID": 2, "post_title": "December 6 Sunday 2026", "post_status": "publish"}]',
            '[{"ID": 1, "post_title": "December 6  Sunday  2026", "post_status": "publish"}]',
        ])
        rest.request = Mock(side_effect=[
            [{'id': 2, 'title': {'raw': VARIANT}, 'status': 'publish'}],
            [{'id': 1, 'title': {'raw': EXACT}, 'status': 'publish'}],
        ])
        for backend in (cli, rest):
            with self.subTest(backend=type(backend).__name__):
                self.assertEqual(backend.post_for_day(DAY), 2)
                self.assertEqual(backend.post_for_day(DAY), 1)

    def test_login_uses_xdg_desktop_outbox_without_folder_prompt(self):
        with tempfile.TemporaryDirectory() as directory:
            inbox = Path(directory) / 'My Desktop' / 'outbox'
            inbox.mkdir(parents=True)
            response = subprocess.CompletedProcess([], 0, str(inbox.parent) + '\n', '')
            with patch.object(watcher.subprocess, 'run', return_value=response) as xdg, \
                 patch.object(watcher, 'ask_text') as prompt, \
                 patch.object(watcher, 'run_inbox', return_value=0) as run:
                self.assertEqual(watcher.main(['--no-gui', '--desktop-outbox']), 0)
            self.assertEqual(xdg.call_args.args[0], ['xdg-user-dir', 'DESKTOP'])
            self.assertEqual(run.call_args.args[1], inbox.resolve())
            prompt.assert_not_called()

    def test_second_process_refuses_inbox_before_setup(self):
        with tempfile.TemporaryDirectory() as directory:
            fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                result = subprocess.run(
                    [sys.executable, str(SOURCE), '--no-gui', directory],
                    capture_output=True, text=True, timeout=10,
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn('该目录已有监视进程', result.stderr)
                self.assertEqual(list(Path(directory).iterdir()), [])
            finally:
                os.close(fd)


if __name__ == '__main__':
    unittest.main()
