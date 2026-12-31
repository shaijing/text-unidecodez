"""Cross-compile CPython 3.13 wheels from Linux using matching interpreter headers."""

import argparse
import platform
import re
import subprocess
import sys
import sysconfig
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {
    "manylinux_2_28_x86_64": (
        "linux-x86_64-gnu",
        "x86_64-linux-gnu.2.28",
        ".cpython-313-x86_64-linux-gnu.so",
    ),
    "manylinux_2_28_aarch64": (
        "linux-aarch64-gnu",
        "aarch64-linux-gnu.2.28",
        ".cpython-313-aarch64-linux-gnu.so",
    ),
    "macosx_12_0_arm64": (
        "macos-aarch64-none",
        "aarch64-macos.12.0-none",
        ".cpython-313-darwin.so",
    ),
    "macosx_12_0_x86_64": ("macos-x86_64-none", "x86_64-macos.12.0-none", ".cpython-313-darwin.so"),
    "win_amd64": ("windows-x86_64-none", "x86_64-windows-gnu", ".cp313-win_amd64.pyd"),
}


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def build(stage, headers, out):
    # Reuse the package metadata, license and pure Python files from the local
    # wheel. Each platform gets a newly compiled binary and a fresh RECORD.
    run("uv", "build", "--wheel", "--python", sys.executable, "--out-dir", stage)
    (base,) = stage.glob("*-cp313-cp313-*.whl")
    for tag, (distribution, target, suffix) in TARGETS.items():
        prefix = f"cpython-{platform.python_version()}-{distribution}"
        install = headers / prefix
        if distribution == "linux-x86_64-gnu":
            include = Path(sysconfig.get_path("include"))
        else:
            if not install.is_dir():
                run("uv", "python", "install", "--no-bin", "--install-dir", headers, prefix)
            include = install / "include"
            if tag != "win_amd64":
                include /= "python3.13"
        if not (include / "Python.h").is_file():
            raise FileNotFoundError(include / "Python.h")
        directory = stage / tag
        with ZipFile(base) as archive:
            archive.extractall(directory)
        package = directory / "text_unidecodez"
        (host_binary,) = package.glob("_native*.so")
        host_binary.unlink()
        flags = [f"-Dpython-lib={install / 'libs/python313.lib'}"] if tag == "win_amd64" else []
        run(
            "zig",
            "build",
            "extension",
            "--prefix",
            package,
            "-Doptimize=ReleaseFast",
            "-Dcpu=baseline",
            f"-Dtarget={target}",
            f"-Dpython={sys.executable}",
            f"-Dpython-include={include}",
            f"-Dextension-suffix={suffix}",
            *flags,
        )
        if not (package / ("_native" + suffix)).is_file():
            raise RuntimeError(f"no extension produced for {tag}")
        (metadata,) = directory.glob("*.dist-info/WHEEL")
        wheel, changes = re.subn(
            r"^Tag: .*", f"Tag: cp313-cp313-{tag}", metadata.read_text(), flags=re.MULTILINE
        )
        if changes != 1:
            raise ValueError("expected exactly one wheel tag")
        metadata.write_text(wheel)
        (metadata.parent / "RECORD").unlink()
        run("uvx", "wheel", "pack", directory, "-d", out)


if __name__ == "__main__":
    if (
        sys.version_info[:2] != (3, 13)
        or sysconfig.get_config_var("Py_GIL_DISABLED")
        or sys.platform != "linux"
        or platform.machine() != "x86_64"
    ):
        sys.exit("Run with standard CPython 3.13 on Linux x86-64")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--headers", type=Path, help="cache directory for uv-managed target interpreters"
    )
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory() as tmp:
        build(Path(tmp), (args.headers or Path(tmp) / "targets").resolve(), args.out.resolve())
