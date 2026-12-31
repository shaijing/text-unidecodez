const std = @import("std");

pub fn build(b: *std.Build) void {
    const target = b.standardTargetOptions(.{});
    const optimize = b.standardOptimizeOption(.{});
    const core = b.addModule("text_unidecodez", .{
        .root_source_file = b.path("src/root.zig"),
        .target = target,
        .optimize = optimize,
    });
    const python = b.option([]const u8, "python", "CPython executable") orelse ".venv/bin/python";
    const config = b.run(&.{
        python, "-c",
        \\import os, sys, sysconfig as s
        \\if sys.implementation.name != 'cpython' or sys.version_info < (3, 13):
        \\    sys.exit('text-unidecodez requires CPython 3.13 or later')
        \\include = s.get_path('include')
        \\if not os.path.isfile(os.path.join(include, 'Python.h')):
        \\    sys.exit(f'Missing {include}/Python.h for {sys.executable}')
        \\print(include)
        \\print(s.get_path('platinclude'))
        \\print(s.get_config_var('EXT_SUFFIX'))
        \\print(int(bool(s.get_config_var('Py_GIL_DISABLED'))))
        \\print(sys.executable)
    });
    var lines = std.mem.tokenizeAny(u8, config, "\r\n");
    const include = lines.next().?;
    const platinclude = lines.next().?;
    const filename = b.fmt("_native{s}", .{lines.next().?});
    const free_threaded = std.mem.eql(u8, lines.next().?, "1");
    const executable = lines.next().?;

    // Let the interpreter headers supply the ABI-specific module initializer.
    const header = b.addWriteFiles().add("py.h",
        \\// Use one alignment specifier for CPython 3.15t's ob_tid in translate-c.
        \\#define _Py_ALIGNED_DEF(N, T) _Alignas(_Alignof(T) > (N) ? _Alignof(T) : (N)) T
        \\#include <Python.h>
        \\static const PyModuleDef_Base pyz_module_head = PyModuleDef_HEAD_INIT;
        \\// translate-c makes structs with bitfields opaque. Ask the C frontend
        \\// for their target-specific layout, including free-threaded builds.
        \\#if PY_MAJOR_VERSION == 3 && PY_MINOR_VERSION == 13
        \\enum {
        \\    pyz_length_offset = offsetof(PyASCIIObject, length),
        \\    pyz_state_offset = offsetof(PyASCIIObject, state),
        \\    pyz_state_size = sizeof(((PyASCIIObject *)0)->state),
        \\    pyz_ascii_size = sizeof(PyASCIIObject),
        \\    pyz_compact_size = sizeof(PyCompactUnicodeObject),
        \\    pyz_data_offset = offsetof(PyUnicodeObject, data)
        \\};
        \\#endif
    );
    const py = b.addTranslateC(.{ .root_source_file = header, .target = target, .optimize = optimize });
    const root = b.createModule(.{
        .root_source_file = b.path("src/main.zig"),
        .target = target,
        .optimize = optimize,
        .link_libc = true,
    });
    if (free_threaded) py.defineCMacro("Py_GIL_DISABLED", "1");
    py.addIncludePath(.{ .cwd_relative = include });
    if (!std.mem.eql(u8, include, platinclude)) py.addIncludePath(.{ .cwd_relative = platinclude });
    root.addImport("py", py.createModule());
    root.addImport("text_unidecodez", core);
    const lib = b.addLibrary(.{ .linkage = .dynamic, .name = "_native", .root_module = root });
    lib.linker_allow_shlib_undefined = true;

    const install = b.addInstallFile(lib.getEmittedBin(), filename);
    b.step("extension", "Install the CPython extension into the build prefix").dependOn(&install.step);
    const inplace = b.addUpdateSourceFiles();
    inplace.addCopyFileToSource(lib.getEmittedBin(), b.pathJoin(&.{ "python", "text_unidecodez", filename }));
    b.getInstallStep().dependOn(&inplace.step);

    const run = b.addSystemCommand(&.{python});
    run.step.dependOn(&inplace.step);
    run.setEnvironmentVariable("PYTHONPATH", "python");
    run.addPassthruArgs();
    b.step("run", "Run Python with the local extension").dependOn(&run.step);

    const tests = b.step("test", "Run Zig and Python tests");
    tests.dependOn(&b.addRunArtifact(b.addTest(.{ .root_module = core })).step);
    // Keep debug test builds separate from the optimized editable install.
    const staging = b.addWriteFiles();
    _ = staging.addCopyFile(b.path("python/text_unidecodez/__init__.py"), "text_unidecodez/__init__.py");
    _ = staging.addCopyFile(lib.getEmittedBin(), b.pathJoin(&.{ "text_unidecodez", filename }));
    const integration = b.addSystemCommand(&.{executable});
    integration.setCwd(staging.getDirectory());
    integration.addArgs(&.{ "-B", "-m", "unittest", "discover", "-s" });
    integration.addDirectoryArg(b.path("tests"));
    tests.dependOn(&integration.step);
}
