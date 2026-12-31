"""Build all supported target wheels with the active CPython ABI."""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = (
    "x86_64-linux-gnu.2.28",
    "aarch64-linux-gnu.2.28",
    "aarch64-macos.12.0",
    "x86_64-macos.12.0",
    "x86_64-windows-gnu",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--headers", type=Path, help="cache for uv-managed target interpreters")
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    command = [
        "uv",
        "build",
        "--wheel",
        "--python",
        sys.executable,
        "--out-dir",
        args.out.resolve(),
    ]
    if args.headers:
        command.append(f"-Cheaders={args.headers.resolve()}")
    for target in TARGETS:
        subprocess.run([*command, f"-Ctarget={target}"], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
