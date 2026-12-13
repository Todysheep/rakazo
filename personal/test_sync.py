import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sync
from sync import git, integrate


class SyncTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(os.chdir, os.getcwd())
        self.tmp = tempfile.TemporaryDirectory()
        os.chdir(self.tmp.name)
        git('init', '-q', '-b', 'main')
        git('config', 'user.name', 'Fixture')
        git('config', 'user.email', 'fixture@example.invalid')
        self.base = self.commit('local', 'base')
        self.fork = self.commit('local', 'personal')
        git('checkout', '-q', '--detach', self.base)

    def tearDown(self):
        self.tmp.cleanup()

    def commit(self, path, value):
        Path(path).parent.mkdir(exist_ok=True, parents=True)
        Path(path).write_text(value)
        git('add', path)
        git('commit', '-qm', 'fixture')
        return git('rev-parse', 'HEAD')

    def test_conflict_and_issue_deduplication(self):
        target = self.commit('local', 'upstream')
        real = sync.call
        published = []

        def fake(*args):
            if args[0] == 'git':
                return real(*args)
            self.assertEqual(args[0:2], ('gh', 'issue'))
            self.assertEqual(args[4], 'Todysheep/rakazo')
            if args[2] == 'list':
                return json.dumps(published)
            self.assertEqual(args[2], 'create')
            self.assertIn('`local`', args[-1])
            published.append({'title': args[-3], 'url': 'mock://issue/1'})
            return published[0]['url']

        with patch.object(sync, 'call', fake):
            for _ in range(2):
                self.assertEqual(integrate('v2.0.0', self.fork, target, True), 'blocked')
        self.assertEqual(len(published), 1)
        self.assertEqual(git('rev-parse', 'main'), self.fork)

    def test_automation_change(self):
        target = self.commit('.github/workflows/example.yml', 'changed')
        self.assertEqual(integrate('v2.0.0', self.fork, target), 'blocked')

    def test_integrate_without_checkout_or_real_push(self):
        target = self.commit('release', 'upstream')
        self.assertEqual(integrate('v2.0.0', self.fork, target), 'ready')
        pushed = []

        def local(*args):
            if args[:2] == ('remote', 'get-url'):
                return 'https://github.com/Todysheep/rakazo.git'
            if args[0] == 'push':
                self.assertEqual(args[1], 'fork')
                pushed.append(args[2].split(':')[0])
                return ''
            return git(*args)

        with patch.object(sync, 'git', local):
            self.assertEqual(integrate('v2.0.0', self.fork, target, True), 'integrated')
        self.assertEqual(git('show', pushed[0]+':local'), 'personal')
        self.assertEqual(git('show', pushed[0]+':release'), 'upstream')
        self.assertEqual(integrate('v2.0.0', pushed[0], target), 'current')


if __name__ == '__main__':
    unittest.main()
