//! Transliteration using the text-unidecode 1.3 mapping.
const std = @import("std");
const emoji = @import("emoji.zig");
const tables = @import("tables.zig");
const romanize = @import("romanize.zig");
pub const unicode = @import("unicode.zig");

// Each BMP entry has a little-endian 16-bit pool offset and a four-bit
// length. scripts/generate_table.py deduplicates repeated replacements.
const table = @embedFile("text-unidecode/table.bin");
const lengths = 2 * 65536;
const pool = lengths + 32768;

/// Return a borrowed ASCII replacement for one Unicode code point.
pub fn replacement(codepoint: u32) []const u8 {
    if (codepoint > 0xffff) return "";
    const i: usize = codepoint;
    const offset = std.mem.readInt(u16, table[2 * i ..][0..2], .little);
    const shift: u3 = @intCast((i & 1) * 4);
    const len = (table[lengths + i / 2] >> shift) & 15;
    return table[pool + @as(usize, offset) ..][0..len];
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

const Policy = enum { compat, ignore, replace, preserve, strict, mapped, korean, pinyin, pinyin_tones };
const Output = enum { text, length, bytes, into, offsets, emoji_lookup };
const EmojiMode = enum { off, shortcode, only, remove };
const Piece = struct {
    bytes: []const u8,
    chars: usize,

    fn ascii(bytes: []const u8) Piece {
        return .{ .bytes = bytes, .chars = bytes.len };
    }
};
/// Immutable after construction. Each edge is indexed by (parent, code point).
const Dictionary = struct {
    const allocator = std.heap.c_allocator;
    const Node = struct { id: u32, value: ?Piece = null };
    const Match = struct { part: Piece, consumed: usize };
    edges: std.AutoHashMapUnmanaged(u64, Node) = .empty,

    fn edge(parent: u32, cp: u32) u64 {
        return (@as(u64, parent) << 32) | cp;
    }

    fn insert(self: *Dictionary, key: []const u8, value: Piece) !void {
        var parent: u32 = 0;
        var it = std.unicode.Wtf8View.initUnchecked(key).iterator();
        while (it.nextCodepoint()) |cp| {
            const entry = try self.edges.getOrPut(allocator, edge(parent, cp));
            const node = entry.value_ptr;
            if (!entry.found_existing) node.* = .{ .id = self.edges.count() };
            parent = node.id;
            if (it.i == key.len) {
                const copy = try allocator.dupe(u8, value.bytes);
                if (node.value) |previous| allocator.free(previous.bytes);
                node.value = .{ .bytes = copy, .chars = value.chars };
            }
        }
    }

    fn longest(self: *const Dictionary, units: anytype) ?Match {
        var parent: u32 = 0;
        var best: ?Match = null;
        for (units, 1..) |cp, count| {
            const node = self.edges.get(edge(parent, cp)) orelse break;
            if (node.value) |part| best = .{ .part = part, .consumed = count };
            parent = node.id;
        }
        return best;
    }

    pub fn destroy(self: *Dictionary) void {
        var it = self.edges.valueIterator();
        while (it.next()) |node| {
            if (node.value) |part| allocator.free(part.bytes);
        }
        self.edges.deinit(allocator);
        allocator.destroy(self);
    }
};

const Options = struct {
    emoji_mode: EmojiMode = .off,
    transform: ?tables.Transform = null,
    spans: ?[][2]usize = null,
    dictionary: ?*const Dictionary = null,
    policy: Policy,
    // Replacement text for .replace, separator between matches for .mapped.
    argument: Piece,
};
const Size = struct {
    bytes: usize = 0,
    chars: usize = 0,
    invalid: ?usize = null,
};

fn literal(cp: u32, scratch: *[4]u8) Piece {
    const n = std.unicode.wtf8Encode(@intCast(cp), scratch) catch unreachable;
    return .{ .bytes = scratch[0..n], .chars = 1 };
}

fn resolve(cp: u32, options: Options, scratch: *[4]u8) ?Piece {
    if (options.emoji_mode == .only or options.emoji_mode == .remove) return literal(cp, scratch);
    switch (options.policy) {
        .mapped, .korean, .pinyin, .pinyin_tones => return literal(cp, scratch),
        else => {},
    }
    const part = replacement(cp);
    if (options.policy == .compat or (cp <= 0xffff and
        !std.mem.eql(u8, part, "[?]") and !std.mem.eql(u8, part, "[?] ")))
        return .ascii(part);
    return switch (options.policy) {
        .compat, .mapped, .korean, .pinyin, .pinyin_tones => unreachable,
        .strict => null,
        .ignore => .ascii(""),
        .replace => options.argument,
        .preserve => literal(cp, scratch),
    };
}

// Resolve complete sequences before applying the per-code-point error policy.
// An explicit mapping wins ties with the built-in emoji trie.
fn longestMatch(units: anytype, options: Options) ?Dictionary.Match {
    const custom = if (options.dictionary) |dict| dict.longest(units) else null;
    if (options.emoji_mode != .off) {
        if (emoji.longest(units)) |match| {
            if (custom == null or match.consumed > custom.?.consumed)
                return .{ .part = .ascii(if (options.emoji_mode == .remove) "" else match.bytes), .consumed = match.consumed };
        }
    }
    if (custom == null and (options.policy == .pinyin or options.policy == .pinyin_tones)) {
        if (romanize.pinyin(units[0], options.policy == .pinyin_tones)) |reading|
            return .{ .part = .{ .bytes = reading.bytes, .chars = reading.chars }, .consumed = 1 };
    }
    return custom;
}

fn compatSize(units: anytype, first: usize) usize {
    var len = first;
    for (units[first..]) |cp| len +|= replacement(cp).len;
    return len;
}

fn compatWrite(units: anytype, first: usize, out: []u8) void {
    if (@TypeOf(units) == []const u8) {
        @memcpy(out[0..first], units[0..first]);
    } else {
        for (units[0..first], 0..) |cp, i| out[i] = @intCast(cp);
    }
    var pos = first;
    for (units[first..]) |cp| {
        const part = replacement(cp);
        @memcpy(out[pos..][0..part.len], part);
        pos += part.len;
    }
}

// Sizing and writing use the same rules. No Python calls or mutable globals.
fn translateUnits(units: anytype, kind: tables.Transform, output: ?[]u8) Size {
    var size: Size = .{};
    var scratch: [4]u8 = undefined;
    var index: usize = 0;
    while (index < units.len) {
        const part: Piece = if (tables.match(kind, units[index..])) |m| part: {
            index += m.consumed;
            break :part .{ .bytes = m.bytes, .chars = m.chars };
        } else part: {
            const cp = units[index];
            index += 1;
            break :part literal(cp, &scratch);
        };
        if (output) |out| @memcpy(out[size.bytes..][0..part.bytes.len], part.bytes);
        size.bytes +|= part.bytes.len;
        size.chars +|= part.chars;
    }
    return size;
}

fn walk(units: anytype, options: Options, output: ?[]u8) Size {
    if (options.transform) |kind| return translateUnits(units, kind, output);
    if (options.policy == .compat and options.dictionary == null and options.spans == null and options.emoji_mode == .off) {
        const first = asciiPrefix(units);
        if (output) |out| {
            compatWrite(units, first, out);
            return .{ .bytes = out.len, .chars = out.len };
        }
        const n = compatSize(units, first);
        return .{ .bytes = n, .chars = n };
    }
    var size: Size = .{};
    var scratch: [4]u8 = undefined;
    var syllable: [16]u8 = undefined;
    var previous_match = false;
    var index: usize = 0;
    while (index < units.len) {
        const match = longestMatch(units[index..], options);
        const piece = if (match) |m| m.part else unmapped: {
            if (options.policy == .korean) {
                // Do not carry a consonant across a dictionary replacement.
                const start = if (previous_match) index else 0;
                const end = if (options.dictionary != null and index + 1 < units.len and
                    longestMatch(units[index + 1 ..], options) != null) index + 1 else units.len;
                if (romanize.hangul(units[start..end], index - start, &syllable)) |bytes| break :unmapped Piece.ascii(bytes);
            }
            break :unmapped resolve(units[index], options, &scratch) orelse return .{ .invalid = index };
        };
        if (options.policy == .mapped or options.policy == .pinyin or options.policy == .pinyin_tones) {
            if (previous_match and match != null and piece.chars != 0) {
                const sep = options.argument;
                if (output) |out| @memcpy(out[size.bytes..][0..sep.bytes.len], sep.bytes);
                size.bytes +|= sep.bytes.len;
                size.chars +|= sep.chars;
            }
            if (piece.chars != 0) previous_match = match != null;
        } else if (options.policy == .korean) {
            previous_match = match != null;
        }
        const start = index;
        index += if (match) |m| m.consumed else 1;
        if (output) |out| @memcpy(out[size.bytes..][0..piece.bytes.len], piece.bytes);
        size.bytes +|= piece.bytes.len;
        const before = size.chars;
        size.chars +|= piece.chars;
        if (options.spans) |spans| {
            if (output != null) @memset(spans[start..index], .{ before, size.chars });
        }
    }
    return size;
}

/// Collapse runs of non-alphanumeric bytes and never truncate a separator.
fn slug(text: []const u8, separator: []const u8, lower: bool, limit: usize, out: ?[]u8) usize {
    var pos: usize = 0;
    var pending = false;
    for (text) |c| {
        if (!std.ascii.isAlphanumeric(c)) {
            pending = pos > 0;
            continue;
        }
        if (pos == limit) break;
        if (pending) {
            if (separator.len >= limit - pos) break;
            if (out) |target| @memcpy(target[pos..][0..separator.len], separator);
            pos += separator.len;
            pending = false;
        }
        if (out) |target| target[pos] = if (lower) std.ascii.toLower(c) else c;
        pos += 1;
    }
    return pos;
}

/// The extension supplies its CPython bindings at compile time. The standalone
/// UTF-8 API and its tests require only the Zig standard library.
pub fn PythonApi(comptime pyz: type) type {
    return struct {
        const Self = @This();

        const Capsule = pyz.Capsule(Dictionary, "text_unidecodez.Dictionary");

        pub fn compileDictionary(args: []const pyz.Object) pyz.Object {
            var items = pyz.Iterator.init(args[0]) orelse return null;
            defer items.deinit();
            const dict = Dictionary.allocator.create(Dictionary) catch return pyz.noMemory();
            dict.* = .{};
            var owned = true;
            defer if (owned) dict.destroy();
            while (items.next()) |item| {
                defer pyz.decref(item);
                const pair = pyz.pair(item) orelse return null;
                const key = pyz.Encoded.init(pair[0]) orelse return null;
                defer key.deinit();
                if (key.chars == 0) return pyz.valueError("empty dictionary key");
                const value = pyz.Encoded.init(pair[1]) orelse return null;
                defer value.deinit();
                dict.insert(key.bytes, .{ .bytes = value.bytes, .chars = value.chars }) catch return pyz.noMemory();
            }
            if (pyz.errorOccurred()) return null;
            const capsule = Capsule.create(dict);
            owned = capsule == null;
            return capsule;
        }

        pub fn field(args: []const pyz.Object) pyz.Object {
            const cp = pyz.nonnegativeCount(args[0]) orelse return null;
            if (cp > 0x10ffff) return pyz.valueError("invalid Unicode code point");
            const column = pyz.enumValue(tables.Field, args[1]) orelse return null;
            return pyz.decode(tables.field(unicode.get(@intCast(cp)).label, column));
        }

        pub fn name(args: []const pyz.Object) pyz.Object {
            const cp = pyz.nonnegativeCount(args[0]) orelse return null;
            if (cp > 0x10ffff) return pyz.valueError("invalid Unicode code point");
            var scratch: [256]u8 = undefined;
            return pyz.decode(tables.name(@intCast(cp), &scratch) orelse return pyz.none());
        }

        pub fn lookupName(args: []const pyz.Object) pyz.Object {
            const key = pyz.Encoded.init(args[0]) orelse return null;
            defer key.deinit();
            const cp = tables.lookup(key.bytes) orelse return pyz.none();
            return pyz.stringFromOrdinal(@intCast(cp));
        }

        pub fn label(args: []const pyz.Object) pyz.Object {
            const locale = pyz.nonnegativeCount(args[1]) orelse return null;
            if (locale >= tables.locale_count) return pyz.valueError("invalid locale index");
            const glyph = pyz.Encoded.init(args[0]) orelse return null;
            defer glyph.deinit();
            return pyz.decode(tables.label(glyph.bytes, locale) orelse return pyz.none());
        }

        pub fn translate(args: []const pyz.Object) pyz.Object {
            const text = args[0];
            if (!pyz.isString(text) or !pyz.isString(args[1])) return pyz.typeError("expected a str");
            const key = pyz.asciiView(args[1]) orelse return null;
            const kind = std.meta.stringToEnum(tables.Transform, key) orelse return pyz.valueError("invalid transform");
            const options: Options = .{ .policy = .mapped, .transform = kind, .argument = .ascii("") };
            const view = pyz.Unicode.init(text) orelse return null;
            defer view.deinit();
            return switch (view) {
                .ascii => if (kind != .full and kind != .emojize)
                    pyz.stringFromObject(text)
                else
                    render(text, pyz.asciiView(text) orelse return null, options, .text, null),
                inline else => |units| render(text, units, options, .text, null),
            };
        }

        const Scan = enum { emoji_list, emoji_count, emoji_test, clusters, cluster_count, width, wide_width };

        pub fn scan(args: []const pyz.Object) pyz.Object {
            const text = args[0];
            if (!pyz.isString(text)) return pyz.typeError("expected a str");
            const mode = pyz.enumValue(Scan, args[1]) orelse return null;
            const view = pyz.Unicode.init(text) orelse return null;
            defer view.deinit();
            return switch (view) {
                .ascii => scanUnits(text, pyz.asciiView(text) orelse return null, mode),
                inline else => |units| scanUnits(text, units, mode),
            };
        }

        fn scanUnits(text: pyz.Object, units: anytype, mode: Scan) pyz.Object {
            if (mode == .cluster_count or mode == .width or mode == .wide_width) {
                const state = if (units.len >= 8192) pyz.detach() else null;
                const n = switch (mode) {
                    .cluster_count => unicode.measure(units, .count),
                    .width => unicode.measure(units, .columns),
                    .wide_width => unicode.measure(units, .wide_columns),
                    else => unreachable,
                };
                if (state != null) pyz.attach(state);
                return pyz.integer(n);
            }
            if (mode == .clusters) {
                var clusters = pyz.ListBuilder.init(null) orelse return null;
                defer clusters.deinit();
                var pos: usize = 0;
                while (pos < units.len) {
                    const end = pos + unicode.next(units[pos..], .count).length;
                    const value = pyz.substring(text, pos, end);
                    if (value == null or !clusters.appendOwned(value)) return null;
                    pos = end;
                }
                return clusters.finish();
            }
            if (mode == .emoji_test) {
                const match = emoji.longest(units);
                return pyz.boolean(match != null and match.?.consumed == units.len);
            }
            var output = if (mode == .emoji_list) pyz.ListBuilder.init(null) orelse return null else null;
            defer if (output) |list| list.deinit();
            var index: usize = 0;
            var count: usize = 0;
            while (index < units.len) {
                if (emoji.longest(units[index..])) |match| {
                    if (output) |*list| {
                        const value = pyz.substring(text, index, index + match.consumed);
                        if (value == null or !list.appendOwned(value)) return null;
                    }
                    index += match.consumed;
                    count += 1;
                } else index += 1;
            }
            if (output) |*list| return list.finish();
            return pyz.integer(count);
        }

        pub fn convert(args: []const pyz.Object) pyz.Object {
            const text = args[0];
            if (!pyz.isString(text)) return pyz.typeError("expected a str");
            const policy = pyz.enumValue(Policy, args[1]) orelse return null;
            const sub = pyz.Encoded.init(args[2]) orelse return null;
            defer sub.deinit();
            const options: Options = .{
                .policy = policy,
                .emoji_mode = pyz.enumValue(EmojiMode, args[6]) orelse return null,
                .argument = .{ .bytes = sub.bytes, .chars = sub.chars },
                .dictionary = if (pyz.isNone(args[5])) null else Capsule.get(args[5]) orelse return null,
            };
            const mode = pyz.enumValue(Output, args[3]) orelse return null;
            const view = pyz.Unicode.init(text) orelse return null;
            defer view.deinit();
            if (view == .ascii and mode == .text and options.dictionary == null)
                return pyz.stringFromObject(text);
            return switch (view) {
                .ascii => render(text, pyz.asciiView(text) orelse return null, options, mode, args[4]),
                inline else => |units| render(text, units, options, mode, args[4]),
            };
        }

        fn run(units: anytype, options: Options, output: ?[]u8) Size {
            if (units.len < 8192) return walk(units, options, output);
            const state = pyz.detach();
            defer pyz.attach(state);
            return walk(units, options, output);
        }

        pub fn slugify(args: []const pyz.Object) pyz.Object {
            const input = pyz.Encoded.init(args[0]) orelse return null;
            defer input.deinit();
            const sep = pyz.Encoded.init(args[1]) orelse return null;
            defer sep.deinit();
            if (sep.chars != sep.bytes.len) return pyz.valueError("separator must be ASCII");
            const lower = (pyz.nonnegativeCount(args[2]) orelse return null) != 0;
            const limit = pyz.nonnegativeCount(args[3]) orelse return null;
            const len = slug(input.bytes, sep.bytes, lower, limit, null);
            const result = pyz.AsciiString.create(len) orelse return null;
            _ = slug(input.bytes, sep.bytes, lower, limit, result.bytes);
            return result.finish();
        }

        fn withOffsets(text: pyz.Object, units: anytype, options: Options) pyz.Object {
            const spans = std.heap.c_allocator.alloc([2]usize, units.len) catch return pyz.noMemory();
            defer std.heap.c_allocator.free(spans);
            var tracked = options;
            tracked.spans = spans;
            var offsets = pyz.ListBuilder.init(@intCast(units.len)) orelse return null;
            defer offsets.deinit();
            const value = render(text, units, tracked, .text, null);
            if (value == null) return null;
            for (spans) |span| {
                const pair = pyz.countPair(span[0], span[1]);
                if (pair == null or !offsets.appendOwned(pair)) {
                    pyz.decref(value);
                    return null;
                }
            }
            return pyz.tupleOwned(value, offsets.finish());
        }

        fn render(text: pyz.Object, units: anytype, options: Options, mode: Output, buffer: pyz.Object) pyz.Object {
            if (mode == .emoji_lookup) {
                const match = emoji.longest(units);
                if (match == null or match.?.consumed != units.len)
                    return pyz.valueError("lookup requires one character or one emoji sequence");
                return render(text, units, options, .text, null);
            }
            if (mode == .offsets) return withOffsets(text, units, options);
            const size = run(units, options, null);
            if (size.invalid) |i| return pyz.encodingError("text-unidecodez", text, i, "no transliteration");
            if (size.bytes > std.math.maxInt(pyz.Count)) return pyz.noMemory();
            switch (mode) {
                .length => return pyz.integer(size.chars),
                .into => {
                    var target = pyz.Buffer.acquire(buffer) orelse return null;
                    defer target.release();
                    if (target.bytes().len < size.bytes) return pyz.bufferError("output buffer is too small");
                    _ = walk(units, options, target.bytes()[0..size.bytes]);
                    return pyz.integer(size.bytes);
                },
                .text => if (size.bytes == size.chars) {
                    const result = pyz.AsciiString.create(size.bytes) orelse return null;
                    _ = run(units, options, result.bytes);
                    return result.finish();
                },
                .bytes => {},
                .offsets, .emoji_lookup => unreachable,
            }
            const result = pyz.Bytes.create(size.bytes) orelse return null;
            _ = run(units, options, result.bytes);
            if (mode == .bytes) return result.object;
            defer pyz.decref(result.object);
            return pyz.decode(result.bytes);
        }

        const Phase = enum { measure, write };
        const Job = struct {
            text: pyz.Object,
            view: pyz.Unicode,
            size: Size = .{},
            ascii: ?pyz.AsciiString = null,
            utf8: ?pyz.Bytes = null,

            fn deinit(self: Job) void {
                if (self.ascii) |value| value.discard();
                if (self.utf8) |value| pyz.decref(value.object);
                self.view.deinit();
                pyz.decref(self.text);
            }

            fn process(self: *Job, options: Options, comptime phase: Phase) void {
                switch (self.view) {
                    .ascii => return,
                    inline else => |units| {
                        if (phase == .measure) {
                            self.size = walk(units, options, null);
                        } else {
                            const dest = if (self.ascii) |s| s.bytes else self.utf8.?.bytes;
                            _ = walk(units, options, dest);
                        }
                    },
                }
            }

            fn allocate(self: *Job) bool {
                if (self.view == .ascii) return true;
                if (self.size.invalid) |i| {
                    _ = pyz.encodingError("text-unidecodez", self.text, i, "no transliteration");
                    return false;
                }
                if (self.size.chars == self.size.bytes) {
                    self.ascii = pyz.AsciiString.create(self.size.bytes) orelse return false;
                } else {
                    self.utf8 = pyz.Bytes.create(self.size.bytes) orelse return false;
                }
                return true;
            }

            fn finish(self: *Job) pyz.Object {
                if (self.view == .ascii) return pyz.stringFromObject(self.text);
                if (self.ascii) |value| {
                    self.ascii = null;
                    return value.finish();
                }
                return pyz.decode(self.utf8.?.bytes);
            }
        };

        // Detached workers never call CPython. Allocation happens between
        // phases with the thread state attached, before publishing any output.
        fn runWorkers(jobs: []Job, options: Options, requested: usize, comptime phase: Phase) void {
            const Worker = struct {
                fn run(group: []Job, opts: Options, start: usize, stride: usize) void {
                    var i = start;
                    while (i < group.len) : (i += stride) group[i].process(opts, phase);
                }
            };
            if (jobs.len == 0) return;
            const state = pyz.detach();
            defer pyz.attach(state);
            var threads: [31]std.Thread = undefined;
            const n = @min(requested, jobs.len, threads.len + 1);
            var spawned: usize = 0;
            for (1..n) |i| {
                threads[spawned] = std.Thread.spawn(.{}, Worker.run, .{ jobs, options, i, n }) catch {
                    for (i..n) |j| Worker.run(jobs, options, j, n);
                    break;
                };
                spawned += 1;
            }
            Worker.run(jobs, options, 0, n);
            for (threads[0..spawned]) |thread| thread.join();
        }

        pub fn parallel(args: []const pyz.Object) pyz.Object {
            var items = pyz.Iterator.init(args[0]) orelse return null;
            defer items.deinit();
            const count = items.length orelse return pyz.typeError("expected a list or tuple");
            const sub = pyz.Encoded.init(args[2]) orelse return null;
            defer sub.deinit();
            const options: Options = .{
                .policy = pyz.enumValue(Policy, args[1]) orelse return null,
                .emoji_mode = pyz.enumValue(EmojiMode, args[5]) orelse return null,
                .argument = .{ .bytes = sub.bytes, .chars = sub.chars },
                .dictionary = if (pyz.isNone(args[3])) null else Capsule.get(args[3]) orelse return null,
            };
            const workers = pyz.nonnegativeCount(args[4]) orelse return null;
            if (workers < 1 or workers > 32) return pyz.valueError("workers must be between 1 and 32");
            const jobs = std.heap.c_allocator.alloc(Job, @intCast(count)) catch return pyz.noMemory();
            defer std.heap.c_allocator.free(jobs);
            var used: usize = 0;
            defer for (jobs[0..used]) |job| job.deinit();
            while (items.next()) |text| {
                if (!pyz.isString(text)) {
                    pyz.decref(text);
                    return pyz.typeError("expected a str");
                }
                const view = pyz.Unicode.init(text) orelse {
                    pyz.decref(text);
                    return null;
                };
                jobs[used] = .{ .text = text, .view = view };
                used += 1;
                if (view == .ascii and options.dictionary != null) jobs[used - 1].view = .{ .latin1 = pyz.asciiView(text) orelse return null };
            }
            if (pyz.errorOccurred()) return null;
            runWorkers(jobs, options, workers, .measure);
            for (jobs) |*job| if (!job.allocate()) return null;
            runWorkers(jobs, options, workers, .write);
            var output = pyz.ListBuilder.init(count) orelse return null;
            defer output.deinit();
            for (jobs) |*job| {
                const value = job.finish();
                if (value == null or !output.appendOwned(value)) return null;
            }
            return output.finish();
        }

        pub fn unidecodeBatch(texts: pyz.Object) pyz.Object {
            if (pyz.isString(texts) or pyz.isBytesLike(texts)) return pyz.typeError("unidecode_batch() expects an iterable of strings");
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
            const state = if (units.len >= 8192) pyz.detach() else null;
            const first = asciiPrefix(units);
            if (first == units.len) {
                if (state != null) pyz.attach(state);
                return pyz.stringFromObject(text);
            }

            // CPython caches one-character ASCII strings, so reuse them in batches.
            if (units.len == 1) {
                const part = replacement(units[0]);
                if (part.len == 1) return pyz.stringFromOrdinal(part[0]);
            }

            const len = compatSize(units, first);
            if (state != null) pyz.attach(state);
            const result = pyz.AsciiString.create(len) orelse return null;
            const writing = if (units.len >= 8192) pyz.detach() else null;
            compatWrite(units, first, result.bytes);
            if (writing != null) pyz.attach(writing);
            return result.finish();
        }
    };
}

test {
    _ = emoji;
    _ = tables;
    _ = unicode;
    _ = romanize;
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
