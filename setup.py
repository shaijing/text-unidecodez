"""Build the CPython extension with Zig for setuptools and PEP 517 frontends."""

import os
import platform
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path
from tempfile import TemporaryDirectory

from setuptools import Extension, setup
from setuptools.command.build_ext import build_ext
from setuptools.errors import SetupError

ROOT = Path(__file__).resolve().parent


def native_target():
    """Keep the wheel platform and the minimum OS targeted by Zig in sync."""
    if sys.platform == "linux":
        triple = sysconfig.get_config_var("MULTIARCH")
        if triple in {"x86_64-linux-gnu", "aarch64-linux-gnu"}:
            arch = triple.removesuffix("-linux-gnu")
            return f"{triple}.2.28", f"manylinux_2_28_{arch}"
    elif sys.platform == "darwin":
        # A universal2 interpreter can run either slice. Zig builds just one.
        arch = platform.machine()
        if arch in {"arm64", "x86_64"}:
            cpu = "aarch64" if arch == "arm64" else arch
            return f"{cpu}-macos.12.0-none", f"macosx_12_0_{arch}"
    elif sys.platform == "win32" and sysconfig.get_platform() == "win-amd64":
        # Use Zig's bundled MinGW toolchain with the interpreter's import library.
        return "x86_64-windows-gnu", "win_amd64"
    return None, None


target, wheel_platform = native_target()


class ZigBuildExt(build_ext):
    def build_extension(self, ext):
        if self.dry_run:
            return
        # Metadata and sdist generation must work without a compiler.
        zig = shutil.which(os.environ.get("ZIG", "zig"))
        if not zig:
            raise SetupError(
                "Zig not found. Install Zig 0.17.1 on PATH or set ZIG to its executable."
            )

        output = Path(self.get_ext_fullpath(ext.name)).resolve()
        module = ext.name.rsplit(".", 1)[-1]
        suffix = output.name.removeprefix(module)
        # A fresh prefix prevents cached build directories from masking missing
        # artifacts. Setuptools decides the filename, including ABI and .pyd/.so.
        with TemporaryDirectory(prefix="text-unidecodez-") as prefix:
            command = [
                zig,
                "build",
                "extension",
                "--prefix",
                prefix,
                f"-Dpython={sys.executable}",
                f"-Dextension-suffix={suffix}",
                "-Doptimize=ReleaseFast",
                "-Dcpu=baseline",
            ]
            if target:
                command.append(f"-Dtarget={target}")
            if self.parallel:
                command.append(f"-j{self.parallel}")
            subprocess.run(command, cwd=ROOT, check=True)
            binary = Path(prefix) / output.name
            if not binary.is_file():
                raise SetupError(f"Zig did not produce the expected extension: {binary}")
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(binary, output)


setup(
    options={"bdist_wheel": {"plat_name": wheel_platform}} if wheel_platform else {},
    ext_modules=[Extension("text_unidecodez._native", sources=[])],
    cmdclass={"build_ext": ZigBuildExt},
)
