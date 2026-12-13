"""Owner-side fast-forward-only integration of the latest upstream stable release.
Run from a trusted control checkout. Never runs merged code with GitHub credentials.
"""
import argparse
import json
import re
import subprocess

UPSTREAM = 'elie222/rakazo'
FORK = 'Todysheep/rakazo'
BRANCH = 'personal-stable'
LOCAL = 'refs/personal/'


def call(*args):
    return subprocess.check_output(args, text=True).strip()


def git(*args):
    return call('git', *args)


def api(path):
    return json.loads(call('gh', 'api', path))


def stable():
    release = api(f'repos/{UPSTREAM}/releases/latest')
    tag = release['tag_name']
    if release['draft'] or release['prerelease'] or not re.fullmatch(r'v\d+\.\d+\.\d+', tag):
        raise ValueError('Expected a published stable release')
    return tag


def ancestor(a, b):
    result = subprocess.run(['git', 'merge-base', '--is-ancestor', a, b])
    if result.returncode not in (0, 1):
        raise RuntimeError('Missing merge history')
    return result.returncode == 0


def report(tag, reason, head, target, paths, apply):
    title = f'[personal-stable] {tag}: {reason}'
    print(title)
    if not apply:
        return 'blocked'
    issues = json.loads(call('gh', 'issue', 'list', '-R', FORK, '-S', f'"{tag}" in:title',
                             '--state', 'open', '--limit', '100', '--json', 'title,url'))
    for issue in issues:
        if issue['title'] == title:
            print(issue['url'])
            return 'blocked'
    files = '\n'.join('- `' + p + '`' for p in paths[:60] if re.fullmatch(r'[\w./-]+', p))
    body = (f'Upstream: [{tag}](https://github.com/{UPSTREAM}/releases/tag/{tag}) `{target}`\n\n'
            f'Personal branch: `{head}`. Sync stopped; no release promoted. Resolve on a separate '
            f'branch, retest the local features and merge back into `{BRANCH}`.\n\n' + files)
    print(call('gh', 'issue', 'create', '-R', FORK, '--title', title, '--body', body))
    return 'blocked'


def integrate(tag, head, target, apply=False):
    if ancestor(target, head):
        return 'current'
    git('merge-base', head, target)
    result = subprocess.run(['git', 'merge-tree', '--write-tree', '--name-only', '-z', head, target],
                            text=True, stdout=subprocess.PIPE)
    if result.returncode == 1:
        paths = result.stdout.partition('\0\0')[0].split('\0')[1:]
        return report(tag, 'merge conflict', head, target, paths, apply)
    if result.returncode:
        raise RuntimeError('Merge preview failed')
    tree = result.stdout.split('\0')[0]
    if not re.fullmatch('[a-f0-9]{40}', tree):
        raise RuntimeError('Invalid preview tree')
    # Do not install new executable CI definitions or rewrite the control program unattended.
    files = git('diff', '--name-only', head, tree, '--', '.github/workflows', '.github/actions', 'personal')
    if files:
        return report(tag, 'review automation changes', head, target, files.splitlines(), apply)
    if not apply:
        return 'ready'
    if git('remote', 'get-url', 'fork') != f'https://github.com/{FORK}.git':
        raise RuntimeError('Unexpected push remote')
    commit = git('commit-tree', tree, '-p', head, '-p', target, '-m', f'Merge upstream stable {tag} into {BRANCH}')
    git('push', 'fork', f'{commit}:refs/heads/{BRANCH}')
    print(commit)
    return 'integrated'


def run(apply):
    tag = stable()
    git('fetch', '-q', '--no-tags', f'https://github.com/{UPSTREAM}.git',
        f'refs/tags/{tag}:{LOCAL}upstream/{tag}')
    git('fetch', '-q', '--no-tags', f'https://github.com/{FORK}.git',
        f'refs/heads/{BRANCH}:{LOCAL}head')
    head = git('rev-parse', LOCAL+'head')
    target = git('rev-parse', LOCAL+'upstream/'+tag+'^{commit}')
    print(tag, head, target)
    if not ancestor('b526d0deb0eb7130f5f014527968918d615ca0cd', head):
        raise RuntimeError('Personal patch history missing')
    return integrate(tag, head, target, apply)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true', help='Push a clean integration or open a deduplicated fork issue')
    print(run(parser.parse_args().apply))
