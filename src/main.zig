const pyz = @import("python.zig");
const core = @import("text_unidecodez");

const native = pyz.Module("text_unidecodez._native", &.{
    pyz.keywords("unidecode", unidecode, "unidecode($module, /, txt)\n--\n\nTransliterate a Unicode string to ASCII."),
});

export fn PyInit__native() callconv(.c) pyz.Object {
    const module = native.create();
    if (module == null) return null;
    // The mapping is immutable and all output storage is private to this call.
    if (!pyz.declareGilNotUsed(module)) {
        pyz.decref(module);
        return null;
    }
    return module;
}

fn unidecode(_: pyz.Object, args: pyz.Object, kwargs: pyz.Object) callconv(.c) pyz.Object {
    const text = pyz.stringArg(args, kwargs, "unidecode", "txt");
    if (text == null) return null;
    const view = pyz.Unicode.init(text) orelse return null;
    defer view.deinit();
    return switch (view) {
        .ascii => pyz.stringFromObject(text),
        inline else => |units| transliterate(text, units),
    };
}

fn transliterate(text: pyz.Object, units: anytype) pyz.Object {
    // ASCII maps to itself, including embedded NULs.
    var first: usize = 0;
    while (first < units.len and units[first] < 128) first += 1;
    if (first == units.len) return pyz.stringFromObject(text);

    var len = first;
    for (units[first..]) |cp| len +|= core.replacement(cp).len;
    const result = pyz.AsciiString.create(len) orelse return null;
    for (units[0..first], 0..) |cp, i| result.bytes[i] = @intCast(cp);
    var pos = first;
    for (units[first..]) |cp| {
        const part = core.replacement(cp);
        @memcpy(result.bytes[pos..][0..part.len], part);
        pos += part.len;
    }
    return result.finish();
}
