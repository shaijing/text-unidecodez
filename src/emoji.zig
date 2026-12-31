//! Unicode Emoji 18.0 sequences. See scripts/generate_emoji.py and unicode/LICENSE.txt.
const std = @import("std");

const trie = @embedFile("unicode/emoji.bin");
const pool: usize = std.mem.readInt(u32, trie[0..4], .little);
const Node = struct {
    bytes: *const [12]u8,

    fn at(index: usize) Node {
        return .{ .bytes = trie[4 + index * 12 ..][0..12] };
    }

    fn child(self: Node, cp: u32) ?Node {
        var start: usize = std.mem.readInt(u16, self.bytes[4..6], .little);
        var end = start + std.mem.readInt(u16, self.bytes[6..8], .little);
        while (start < end) {
            const mid = start + (end - start) / 2;
            const node = Node.at(mid);
            const key = std.mem.readInt(u32, node.bytes[0..4], .little);
            if (key == cp) return node;
            if (key < cp) start = mid + 1 else end = mid;
        }
        return null;
    }

    fn shortcode(self: Node) ?[]const u8 {
        const token = std.mem.readInt(u32, self.bytes[8..12], .little);
        if (token == 0) return null;
        return trie[pool + (token & 0xffffff) ..][0 .. token >> 24];
    }
};

pub const Match = struct { bytes: []const u8, consumed: usize };

/// Input consists of code points. Prefer a complete ZWJ sequence over its parts.
pub fn longest(units: anytype) ?Match {
    // Every ASCII-led emoji is a keycap with a non-ASCII second code point.
    if (units.len == 0 or (units[0] < 128 and (units.len == 1 or units[1] < 128))) return null;
    var node = Node.at(0);
    var best: ?Match = null;
    for (units, 1..) |cp, count| {
        node = node.child(cp) orelse break;
        if (node.shortcode()) |bytes| {
            // VS15 requests text presentation for the preceding symbol.
            if (count < units.len and units[count] == 0xfe0e) return null;
            best = .{ .bytes = bytes, .consumed = count };
        }
    }
    return best;
}

test "longest emoji and explicit text presentation" {
    const units = [_]u32{ 0x1f469, 0x1f3fd, 0x200d, 0x1f4bb, 'x' };
    const match = longest(&units).?;
    try std.testing.expectEqual(@as(usize, 4), match.consumed);
    try std.testing.expectEqualStrings(":woman_technologist_medium_skin_tone:", match.bytes);
    try std.testing.expect(longest(&[_]u16{ 0x2764, 0xfe0e }) == null);
    try std.testing.expect(longest("123#*") == null);
}
