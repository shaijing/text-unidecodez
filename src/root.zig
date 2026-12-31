//! Transliteration using the unmodified text-unidecode 1.3 mapping.
const std = @import("std");

const data = @embedFile("text-unidecode/data.bin");

// The file starts at U+0001. Entries are NUL-separated, with no separator
// after the final entry. Build the index once, without runtime initialization.
const offsets = blk: {
    @setEvalBranchQuota(2_000_000);
    var starts: [0x10001]u32 = undefined;
    starts[0] = 0;
    starts[1] = 0;
    var next = 2;
    for (data, 0..) |byte, i| {
        if (byte > 127) @compileError("expected ASCII replacements");
        if (byte == 0) {
            starts[next] = i + 1;
            next += 1;
        }
    }
    if (next != 0x10000) @compileError("expected 65535 replacements");
    starts[next] = data.len + 1;
    break :blk starts;
};

/// Return a borrowed ASCII replacement for one Unicode code point.
pub fn replacement(codepoint: u32) []const u8 {
    if (codepoint == 0) return "\x00";
    if (codepoint > 0xffff) return "";
    const i: usize = codepoint;
    return data[offsets[i] .. offsets[i + 1] - 1];
}

/// Count leading ASCII code units in UTF-8 or CPython's 1/2/4-byte strings.
pub fn asciiPrefix(units: anytype) usize {
    const T = std.meta.Elem(@TypeOf(units));
    var i: usize = 0;
    if (std.simd.suggestVectorLength(T)) |width| {
        const Vec = @Vector(width, T);
        while (units.len - i >= width) : (i += width) {
            const block: Vec = units[i..][0..width].*;
            if (@reduce(.Or, block >= @as(Vec, @splat(128)))) break;
        }
    }
    while (i < units.len and units[i] < 128) i += 1;
    return i;
}

/// Transliterate UTF-8 text with one exact-sized allocation owned by the caller.
pub fn unidecode(allocator: std.mem.Allocator, text: []const u8) ![]u8 {
    const first = asciiPrefix(text);
    if (first == text.len) return allocator.dupe(u8, text);
    const view = try std.unicode.Utf8View.init(text[first..]);
    var size = first;
    var it = view.iterator();
    while (it.nextCodepoint()) |cp| {
        size = try std.math.add(usize, size, replacement(cp).len);
    }
    const output = try allocator.alloc(u8, size);
    @memcpy(output[0..first], text[0..first]);
    var pos = first;
    it = view.iterator();
    while (it.nextCodepoint()) |cp| {
        const part = replacement(cp);
        @memcpy(output[pos..][0..part.len], part);
        pos += part.len;
    }
    return output;
}

/// The extension supplies its CPython bindings at compile time. The standalone
/// UTF-8 API and its tests require only the Zig standard library.
pub fn PythonApi(comptime pyz: type) type {
    return struct {
        const Self = @This();

        pub fn unidecodeBatch(texts: pyz.Object) pyz.Object {
            if (pyz.isString(texts)) return pyz.typeError("unidecode_batch() expects an iterable of strings, got str");
            var items = pyz.Iterator.init(texts) orelse return null;
            defer items.deinit();
            var output = pyz.ListBuilder.init(items.length) orelse return null;
            defer output.deinit();

            while (items.next()) |text| {
                defer pyz.decref(text);
                const value = Self.unidecode(text);
                if (value == null or !output.appendOwned(value)) return null;
            }
            if (pyz.errorOccurred()) return null;
            return output.finish();
        }

        pub fn unidecode(text: pyz.Object) pyz.Object {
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
            const first = asciiPrefix(units);
            if (first == units.len) return pyz.stringFromObject(text);

            // CPython caches one-character ASCII strings, so reuse them in batches.
            if (units.len == 1) {
                const part = replacement(units[0]);
                if (part.len == 1) return pyz.stringFromOrdinal(part[0]);
            }

            var len = first;
            for (units[first..]) |cp| len +|= replacement(cp).len;
            const result = pyz.AsciiString.create(len) orelse return null;
            if (@TypeOf(units) == []const u8) {
                @memcpy(result.bytes[0..first], units[0..first]);
            } else {
                for (units[0..first], 0..) |cp, i| result.bytes[i] = @intCast(cp);
            }
            var pos = first;
            for (units[first..]) |cp| {
                const part = replacement(cp);
                @memcpy(result.bytes[pos..][0..part.len], part);
                pos += part.len;
            }
            return result.finish();
        }
    };
}

test "ASCII prefix across vector boundaries and unaligned slices" {
    inline for (.{ u8, u16, u32 }) |T| {
        var buffer: [139]T = @splat('x');
        const units = buffer[1..];
        for (0..units.len) |i| {
            try std.testing.expectEqual(i, asciiPrefix(units[0..i]));
            units[i] = 128;
            try std.testing.expectEqual(i, asciiPrefix(units[0..]));
            units[i] = 0;
        }
    }
}

test "allocate exactly the result length for expansion and contraction" {
    inline for (.{ "abc", "北京", "😀😀😀x", "abc\x00😀" }, .{ "abc", "Bei Jing ", "x", "abc\x00" }) |input, expected| {
        var buffer: [expected.len]u8 = undefined;
        var fixed = std.heap.FixedBufferAllocator.init(&buffer);
        const actual = try unidecode(fixed.allocator(), input);
        try std.testing.expectEqualStrings(expected, actual);
    }
}

test "UTF-8, embedded NUL, and supplementary characters" {
    const result = try unidecode(std.testing.allocator, "kožušček\x00北京 😀 Москва");
    defer std.testing.allocator.free(result);
    try std.testing.expectEqualStrings("kozuscek\x00Bei Jing   Moskva", result);
}

test "mapping boundaries" {
    try std.testing.expectEqualStrings("\x01", replacement(1));
    try std.testing.expectEqualStrings("[?] ", replacement(0xd800));
    try std.testing.expectEqualStrings("", replacement(0xffff));
    try std.testing.expectEqualStrings("", replacement(0x10000));
}

test "reject malformed UTF-8" {
    try std.testing.expectError(error.InvalidUtf8, unidecode(std.testing.allocator, "\xff"));
}
