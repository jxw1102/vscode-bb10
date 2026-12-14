#!/usr/bin/env python3
"""Install native entry points for Git aliases and standalone shell helpers."""

from pathlib import Path
import shutil
import sys


SHELL_COMMANDS = (
    "git-difftool--helper", "git-filter-branch", "git-merge-octopus",
    "git-merge-one-file", "git-merge-resolve", "git-mergetool",
    "git-quiltimport", "git-request-pull", "git-submodule", "git-web--browse",
)


def main():
    prefix = Path(sys.argv[1])
    git = prefix / "bin/git"
    launcher = Path(sys.argv[2])
    for folder in (prefix / "bin", prefix / "libexec/git-core"):
        for command in folder.iterdir():
            if command == git or not command.is_file() or not command.samefile(git):
                continue
            command.unlink()
            shutil.copy2(launcher, command)

    exec_path = prefix / "libexec/git-core"
    scripts = exec_path / "shell"
    scripts.mkdir()
    for name in SHELL_COMMANDS:
        command = exec_path / name
        if command.is_file():
            command.rename(scripts / name)
            shutil.copy2(launcher, command)
    print(git)


if __name__ == "__main__":
    main()
