import subprocess
import sys
import sysconfig
from pathlib import Path

from setuptools import Extension, setup
from setuptools.command.build_ext import build_ext

# Select the same glibc baseline as the cross-compiled Linux wheels.
target_args = []
wheel_options = {}
triple = sysconfig.get_config_var("MULTIARCH")
if "bdist_wheel" in sys.argv and triple in {"x86_64-linux-gnu", "aarch64-linux-gnu"}:
    target_args = [f"-Dtarget={triple}.2.28"]
    wheel_options["plat_name"] = "manylinux_2_28_" + triple.removesuffix("-linux-gnu")


class ZigBuildExt(build_ext):
    def build_extension(self, ext):
        output_dir = Path(self.get_ext_fullpath(ext.name)).resolve().parent
        subprocess.run(
            [
                "zig",
                "build",
                "extension",
                "--prefix",
                str(output_dir),
                f"-Dpython={sys.executable}",
                "-Doptimize=ReleaseFast",
                "-Dcpu=baseline",
                *target_args,
            ],
            check=True,
        )


setup(
    options={"bdist_wheel": wheel_options},
    ext_modules=[Extension("text_unidecodez._native", sources=[])],
    cmdclass={"build_ext": ZigBuildExt},
)
