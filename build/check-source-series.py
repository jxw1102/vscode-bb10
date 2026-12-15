"""Recognize a fully patched Electron dependency without modifying its checkout."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def matches(checkout, revision, patches):
    # Later patches can replace earlier hunks. Compare against the result of
    # applying the complete series to the pinned revision in a private index.
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / 'index'))

        def git(*args, **kwargs):
            return subprocess.check_output(['git', *args], cwd=checkout, env=env, **kwargs)

        # Include both names of renames. Only materialize entries in scope,
        # since Chromium has hundreds of thousands of unrelated paths.
        paths = set()
        for direction in ([], ['--reverse']):
            stats = git('apply', *direction, '--numstat', '-z', *patches)
            paths.update(os.fsdecode(row.split(b'\t', 2)[2])
                         for row in stats.split(b'\0') if row)
        entries = git('ls-tree', '-rz', revision, '--', *sorted(paths))
        git('update-index', '-z', '--index-info', input=entries)
        for patch in patches:
            git('apply', '--cached', '--whitespace=nowarn', patch)
        # git diff omits files that should be absent, including rename sources.
        present = {os.fsdecode(name) for name in git('ls-files', '-z').split(b'\0')}
        if any(os.path.lexists(Path(checkout) / name) for name in paths - present):
            return False
        return not git('diff', '--name-only', '-z', '--no-ext-diff')


if __name__ == '__main__':
    sys.exit(0 if matches(sys.argv[1], sys.argv[2], sys.argv[3:]) else 3)
