const pyz = @import("python.zig");
const core = @import("text_unidecodez");

const native = pyz.Module("text_unidecodez._native", &.{
    pyz.singleArgMethod("unidecode", "txt", unidecode, "Transliterate a Unicode string to ASCII."),
    pyz.singleArgMethod("unidecode_batch", "texts", unidecodeBatch, "Transliterate an iterable of strings and return a list in input order."),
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

fn unidecodeBatch(texts: pyz.Object) pyz.Object {
    if (pyz.isString(texts)) return pyz.typeError("unidecode_batch() expects an iterable of strings, got str");
    return pyz.mapToList(texts, unidecode);
}

fn unidecode(text: pyz.Object) pyz.Object {
    if (!pyz.isString(text)) return pyz.typeError("expected a str");
    const view = pyz.Unicode.init(text) orelse return null;
    defer view.deinit();
    return switch (view) {
        .ascii => pyz.stringFromObject(text),
        inline else => |units| transliterate(text, units),
    };
}

fn transliterate(text: pyz.Object, units: anytype) pyz.Object {
    // ASCII maps to itself, including embedded NULs.
    const first = core.asciiPrefix(units);
    if (first == units.len) return pyz.stringFromObject(text);

    // CPython caches one-character ASCII strings, so reuse them in batches.
    if (units.len == 1) {
        const part = core.replacement(units[0]);
        if (part.len == 1) return pyz.stringFromOrdinal(part[0]);
    }

    var len = first;
    for (units[first..]) |cp| len +|= core.replacement(cp).len;
    const result = pyz.AsciiString.create(len) orelse return null;
    if (@TypeOf(units) == []const u8) {
        @memcpy(result.bytes[0..first], units[0..first]);
    } else {
        for (units[0..first], 0..) |cp, i| result.bytes[i] = @intCast(cp);
    }
    var pos = first;
    for (units[first..]) |cp| {
        const part = core.replacement(cp);
        @memcpy(result.bytes[pos..][0..part.len], part);
        pos += part.len;
    }
    return result.finish();
}
