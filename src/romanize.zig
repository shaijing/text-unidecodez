//! Unihan Mandarin readings and Revised Romanization-style Hangul syllables.
//! Context covers common sound changes. Lexical exceptions need a dictionary.
const std = @import("std");

const mandarin = @embedFile("unicode/pinyin.bin");
const readings: usize = std.mem.readInt(u32, mandarin[0..4], .little);
const Reading = struct { bytes: []const u8, chars: usize };

fn indexAt(index: usize) usize {
    return std.mem.readInt(u16, mandarin[4 + index * 2 ..][0..2], .little);
}

pub fn pinyin(cp: u32, tones: bool) ?Reading {
    if (cp > 0x10ffff) return null;
    const page = indexAt(cp >> 8);
    if (page == 0) return null;
    const offset = indexAt(0x1100 + (page - 1) * 256 + (cp & 0xff));
    if (offset == 0) return null;
    const data = mandarin[readings + offset ..];
    const plain_length: usize = data[1];
    const bytes = if (tones) data[3 + plain_length ..][0..data[2]] else data[3..][0..plain_length];
    return .{ .bytes = bytes, .chars = data[0] };
}

test "Mandarin tone marks and diaeresis" {
    try std.testing.expectEqualStrings("nü", pinyin('女', false).?.bytes);
    try std.testing.expectEqualStrings("nǚ", pinyin('女', true).?.bytes);
    try std.testing.expect(pinyin('!', false) == null);
}

const onset = [_][]const u8{ "g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch", "k", "t", "p", "h" };
const medial = [_][]const u8{ "a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo", "u", "wo", "we", "wi", "yu", "eu", "ui", "i" };
const coda = [_][]const u8{ "", "k", "k", "k", "n", "n", "n", "t", "l", "k", "m", "l", "l", "l", "p", "l", "m", "p", "p", "t", "t", "ng", "t", "t", "k", "t", "p", "t" };

const Boundary = struct { left: []const u8, right: []const u8 };
const liaison = [_]Boundary{
    .{ .left = "", .right = "" },   .{ .left = "", .right = "g" },  .{ .left = "", .right = "kk" }, .{ .left = "k", .right = "s" },
    .{ .left = "", .right = "n" },  .{ .left = "n", .right = "j" }, .{ .left = "n", .right = "" },  .{ .left = "", .right = "d" },
    .{ .left = "", .right = "r" },  .{ .left = "l", .right = "g" }, .{ .left = "l", .right = "m" }, .{ .left = "l", .right = "b" },
    .{ .left = "l", .right = "s" }, .{ .left = "l", .right = "t" }, .{ .left = "l", .right = "p" }, .{ .left = "l", .right = "" },
    .{ .left = "", .right = "m" },  .{ .left = "", .right = "b" },  .{ .left = "p", .right = "s" }, .{ .left = "", .right = "s" },
    .{ .left = "", .right = "ss" }, .{ .left = "ng", .right = "" }, .{ .left = "", .right = "j" },  .{ .left = "", .right = "ch" },
    .{ .left = "", .right = "k" },  .{ .left = "", .right = "t" },  .{ .left = "", .right = "p" },  .{ .left = "", .right = "" },
};

fn boundary(last: usize, initial: usize, vowel: usize) Boundary {
    if (initial == 11) {
        if (vowel == 20 and (last == 7 or last == 25)) return .{ .left = "", .right = if (last == 7) "j" else "ch" };
        return liaison[last];
    }
    if ((last == 4 and initial == 5) or (last == 8 and (initial == 2 or initial == 5)))
        return .{ .left = "l", .right = "l" };
    if (last == 27 and (initial == 0 or initial == 3 or initial == 12))
        return .{ .left = "", .right = switch (initial) {
            0 => "k",
            3 => "t",
            else => "ch",
        } };
    var pair: Boundary = .{ .left = coda[last], .right = onset[initial] };
    if (initial == 5 and last != 0) pair.right = "n";
    if ((initial == 2 or initial == 6 or initial == 5) and pair.left.len == 1) {
        pair.left = switch (pair.left[0]) {
            'k' => "ng",
            't' => "n",
            'p' => "m",
            else => pair.left,
        };
    }
    return pair;
}

fn syllable(cp: u32) bool {
    return cp >= 0xac00 and cp <= 0xd7a3;
}

pub fn hangul(units: anytype, index: usize, buffer: *[16]u8) ?[]const u8 {
    if (!syllable(units[index])) return null;
    const code = @as(usize, units[index]) - 0xac00;
    const initial = code / 588;
    const vowel = (code / 28) % 21;
    const last = code % 28;
    var left = onset[initial];
    var right = coda[last];
    if (index > 0 and syllable(units[index - 1])) {
        const prev = @as(usize, units[index - 1]) - 0xac00;
        left = boundary(prev % 28, initial, vowel).right;
    }
    if (index + 1 < units.len and syllable(units[index + 1])) {
        const next = @as(usize, units[index + 1]) - 0xac00;
        right = boundary(last, next / 588, (next / 28) % 21).left;
    }
    var n: usize = 0;
    for ([_][]const u8{ left, medial[vowel], right }) |part| {
        @memcpy(buffer[n..][0..part.len], part);
        n += part.len;
    }
    return buffer[0..n];
}

test "Korean syllables and liaison" {
    const word = [_]u16{ '한', '국', '어' };
    var buf: [16]u8 = undefined;
    try std.testing.expectEqualStrings("han", hangul(&word, 0, &buf).?);
    try std.testing.expectEqualStrings("gu", hangul(&word, 1, &buf).?);
    try std.testing.expectEqualStrings("geo", hangul(&word, 2, &buf).?);
}
