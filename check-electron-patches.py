#!/usr/bin/env python3
"""Replay an Electron dependency's patches into a disposable Git index."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("electron", type=Path)
    parser.add_argument(
        "--component",
        default="chromium",
        choices=("chromium", "node", "v8", "boringssl", "devtools_frontend", "ffmpeg", "nan", "perfetto", "webrtc"),
    )
    parser.add_argument("--base-patch", type=Path, help="apply a platform patch before Electron's series")
    parser.add_argument("--output", type=Path, help="write the merged patch after a successful replay")
    args = parser.parse_args()
    patches = args.electron.resolve() / "patches" / args.component
    overrides = Path(__file__).resolve().parent / "patches" / args.component
    patch_names = (patches / ".patches").read_text().splitlines()
    if not patch_names:
        parser.error(f"Electron's {args.component} patch list is empty")

    git = ["git", "-C", str(args.checkout.resolve())]
    with tempfile.TemporaryDirectory() as temp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(temp) / "index"))
        subprocess.run(git + ["read-tree", "HEAD"], env=env, check=True)
        if args.base_patch:
            subprocess.run(
                git + ["apply", "--cached", "--", str(args.base_patch.resolve())],
                env=env,
                check=True,
            )
        for number, name in enumerate(patch_names, start=1):
            patch = overrides / name
            if not patch.is_file():
                patch = patches / name
            status = subprocess.run(
                git + ["apply", "--cached", "--", str(patch)],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )
            if status.returncode:
                print(f"Stopped at patch {number}/{len(patch_names)}: {name}")
                print(status.stdout, end="")
                return 1
        if args.component == "node":
            libuv_patch = overrides.parent / "libuv" / "bb10-compat.patch"
            subprocess.run(
                git + ["apply", "--cached", "--directory=deps/uv", "--", str(libuv_patch)],
                env=env,
                check=True,
            )
            for name in ("bb10-libuv-gn.patch", "bb10-cares.patch", "bb10-libuv-inotify.patch", "bb10-node-runtime.patch"):
                subprocess.run(
                    git + ["apply", "--cached", "--", str(overrides / name)],
                    env=env,
                    check=True,
                )
        if args.component == "v8":
            subprocess.run(
                git + ["apply", "--cached", "--", str(overrides / "bb10-type-parser.patch")],
                env=env,
                check=True,
            )
        if args.output:
            merged = subprocess.check_output(
                git + ["diff", "--cached", "--binary", "--full-index", "HEAD"],
                env=env,
            )
            args.output.write_bytes(merged)
        print(f"Applied all {len(patch_names)} {args.component} patches to the temporary index")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
