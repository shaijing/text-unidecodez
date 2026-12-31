const std = @import("std");
const zigforge = @import("zigforge");

pub fn build(b: *std.Build) void {
    const target = b.standardTargetOptions(.{});
    const optimize = b.standardOptimizeOption(.{});
    const core = b.addModule("text_unidecodez", .{
        .root_source_file = b.path("src/root.zig"),
        .target = target,
        .optimize = optimize,
    });

    // Direct Zig builds use the checkout's interpreter. PEP 517 provides -Dpython.
    if (!b.user_input_options.contains("python")) {
        const venv = if (b.graph.host.result.os.tag == .windows) ".venv/Scripts/python.exe" else ".venv/bin/python";
        _ = b.addUserInputOption("python", venv) catch @panic("OOM");
    }
    const ext = zigforge.addExtension(b, .{
        .root_source_file = b.path("src/main.zig"),
        .target = target,
        .optimize = optimize,
        .extra_header = unicode_layout,
    });
    ext.lib.root_module.addImport("text_unidecodez", core);
    zigforge.installExtension(b, ext);

    const binary = ext.lib.getEmittedBin();
    const inplace = b.addUpdateSourceFiles();
    inplace.addCopyFileToSource(binary, b.pathJoin(&.{ "python", "text_unidecodez", ext.filename }));
    b.getInstallStep().dependOn(&inplace.step);

    const run = b.addSystemCommand(&.{ext.python});
    run.step.dependOn(&inplace.step);
    run.setEnvironmentVariable("PYTHONPATH", "python");
    run.addPassthruArgs();
    b.step("run", "Run Python with the local extension").dependOn(&run.step);

    const tests = b.step("test", "Run Zig and Python tests");
    tests.dependOn(&b.addRunArtifact(b.addTest(.{ .root_module = core })).step);
    // Keep debug test builds separate from the optimized editable install.
    const staging = b.addWriteFiles();
    _ = staging.addCopyDirectory(b.path("python/text_unidecodez"), "text_unidecodez", .{
        .include_extensions = &.{".py"},
    });
    _ = staging.addCopyFile(binary, b.pathJoin(&.{ "text_unidecodez", ext.filename }));
    const executable = if (std.fs.path.dirname(ext.python) != null and !std.fs.path.isAbsolute(ext.python))
        b.root.joinString(b.allocator, ext.python) catch @panic("OOM")
    else
        ext.python;
    const integration = b.addSystemCommand(&.{executable});
    integration.setCwd(staging.getDirectory());
    integration.addArgs(&.{ "-B", "-m", "unittest", "discover", "-s" });
    integration.addDirectoryArg(b.path("tests"));
    tests.dependOn(&integration.step);
}

const unicode_layout =
    \\// translate-c makes structs with bitfields opaque. Ask the C frontend
    \\// for their target-specific layout, including free-threaded builds.
    \\#if PY_MAJOR_VERSION == 3 && PY_MINOR_VERSION <= 13
    \\enum {
    \\    pyz_length_offset = offsetof(PyASCIIObject, length),
    \\    pyz_state_offset = offsetof(PyASCIIObject, state),
    \\    pyz_state_size = sizeof(((PyASCIIObject *)0)->state),
    \\    pyz_ascii_size = sizeof(PyASCIIObject),
    \\    pyz_compact_size = sizeof(PyCompactUnicodeObject),
    \\    pyz_data_offset = offsetof(PyUnicodeObject, data)
    \\};
    \\#endif
;
