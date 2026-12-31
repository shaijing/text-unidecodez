//! Range table generated from the Unicode 18.0 character database.
const std = @import("std");
const ranges = @embedFile("unicode/properties.bin");

pub const Break = enum(u4) { other, cr, lf, control, extend, zwj, ri, prepend, spacing, l, v, t, lv, lvt };
const Indic = enum(u2) { none, linker, extend, consonant };

pub const Properties = struct {
    label: u16,
    flags: packed struct(u8) {
        gcb: Break,
        indic: Indic,
        pictographic: bool,
        presentation: bool,
    },
    columns: packed struct(u8) {
        wide: bool,
        ambiguous: bool,
        zero: bool,
        emoji: bool,
        unused: u4,
    },
};

pub fn get(cp: u32) Properties {
    var lo: usize = 0;
    var hi: usize = ranges.len / 8;
    while (lo + 1 < hi) {
        const mid = lo + (hi - lo) / 2;
        const start = std.mem.readInt(u32, ranges[mid * 8 ..][0..4], .little);
        if (start <= cp) lo = mid else hi = mid;
    }
    const data = ranges[lo * 8 ..][0..8];
    return .{
        .label = std.mem.readInt(u16, data[4..6], .little),
        .flags = @bitCast(data[6]),
        .columns = @bitCast(data[7]),
    };
}

// UAX #29, revision 49. State is reset at each extended grapheme boundary.
const Context = struct {
    prev: Break = .other,
    pict_extend: bool = false,
    pict_zwj: bool = false,
    after_linker: bool = false,
    odd_ri: bool = false,

    fn push(self: *Context, p: Properties) void {
        const b = p.flags.gcb;
        self.pict_zwj = self.pict_extend and b == .zwj;
        self.pict_extend = p.flags.pictographic or (self.pict_extend and b == .extend);
        self.after_linker = switch (p.flags.indic) {
            .linker => true,
            .extend => self.after_linker,
            else => false,
        };
        self.odd_ri = b == .ri and !self.odd_ri;
        self.prev = b;
    }

    fn joins(self: Context, p: Properties) bool {
        const a = self.prev;
        const b = p.flags.gcb;
        if (a == .cr and b == .lf) return true;
        if (a == .cr or a == .lf or a == .control or b == .cr or b == .lf or b == .control) return false;
        if (a == .l and (b == .l or b == .v or b == .lv or b == .lvt)) return true;
        if ((a == .lv or a == .v) and (b == .v or b == .t)) return true;
        if ((a == .lvt or a == .t) and b == .t) return true;
        if (b == .extend or b == .zwj or b == .spacing or a == .prepend) return true;
        if (self.after_linker and p.flags.indic == .consonant) return true;
        if (self.pict_zwj and p.flags.pictographic) return true;
        return self.odd_ri and b == .ri;
    }
};

pub const Metric = enum { count, columns, wide_columns };
pub const Cluster = struct { length: usize, width: usize };

/// Consume one cluster from a non-empty code-point slice. Width is the
/// largest visible base width in the cluster, including emoji presentation.
pub fn next(units: anytype, comptime metric: Metric) Cluster {
    if (units[0] < 128 and (units.len == 1 or units[1] < 128)) {
        return .{
            .length = if (units[0] == '\r' and units.len > 1 and units[1] == '\n') 2 else 1,
            .width = @intFromBool(units[0] >= 32 and units[0] < 127),
        };
    }
    var state: Context = .{};
    var width: usize = 0;
    var length: usize = 0;
    var emoji_base = false;
    for (units, 0..) |cp, i| {
        const prop = get(cp);
        if (i != 0 and !state.joins(prop)) break;
        state.push(prop);
        if (metric != .count) {
            const modifier = cp >= 0x1f3fb and cp <= 0x1f3ff;
            if (emoji_base and (cp == 0xfe0f or cp == 0x20e3 or modifier)) width = 2;
            if (!prop.columns.zero or (modifier and i == 0)) {
                const wide = prop.columns.wide or (prop.columns.ambiguous and metric == .wide_columns);
                const text_variant = i + 1 < units.len and units[i + 1] == 0xfe0e;
                const presentation = prop.flags.presentation and !text_variant;
                width = @max(width, if (wide or presentation) @as(usize, 2) else 1);
            }
            emoji_base = prop.columns.emoji;
        }
        length += 1;
    }
    return .{ .length = length, .width = width };
}

pub fn measure(units: anytype, comptime metric: Metric) usize {
    var pos: usize = 0;
    var result: usize = 0;
    while (pos < units.len) {
        const cluster = next(units[pos..], metric);
        pos += cluster.length;
        result += if (metric == .count) 1 else cluster.width;
    }
    return result;
}

test "extended grapheme clusters and columns" {
    const units = [_]u32{ 'e', 0x301, 0x1f469, 0x200d, 0x1f4bb, 0x4e2d, '\r', '\n' };
    try std.testing.expectEqual(4, measure(units[0..], .count));
    try std.testing.expectEqual(5, measure(units[0..], .columns));
}
