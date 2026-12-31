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

/// Transliterate UTF-8 text. The caller owns the returned slice.
pub fn unidecode(allocator: std.mem.Allocator, text: []const u8) ![]u8 {
    const view = try std.unicode.Utf8View.init(text);
    var it = view.iterator();
    var output: std.ArrayList(u8) = .empty;
    errdefer output.deinit(allocator);
    try output.ensureTotalCapacity(allocator, text.len);
    while (it.nextCodepoint()) |cp| {
        try output.appendSlice(allocator, replacement(cp));
    }
    return output.toOwnedSlice(allocator);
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
