//! Reusable CPython bindings. No application-specific imports.
const std = @import("std");
const py = @import("py");

pub const Object = [*c]py.PyObject;
pub const Count = py.Py_ssize_t;
pub const free_threaded = @hasDecl(py, "Py_GIL_DISABLED");

pub fn Module(comptime name: [:0]const u8, comptime methods: []const py.PyMethodDef) type {
    return struct {
        // CPython retains the method table and updates m_base.
        var table = methods[0..methods.len].* ++ [_]py.PyMethodDef{.{}};
        var definition: py.PyModuleDef = .{
            .m_base = py.pyz_module_head,
            .m_name = name,
            .m_size = 0,
            .m_methods = &table,
        };

        pub fn create() Object {
            return py.PyModule_Create2(&definition, py.PYTHON_API_VERSION);
        }
    };
}

pub fn declareGilNotUsed(module: Object) bool {
    if (!free_threaded) return true;
    return py.PyUnstable_Module_SetGIL(module, py.Py_MOD_GIL_NOT_USED) == 0;
}

pub const decref = py.Py_DecRef;

pub fn keywords(name: [:0]const u8, callback: py.PyCFunctionWithKeywords, doc: [:0]const u8) py.PyMethodDef {
    return .{ .ml_name = name, .ml_meth = @ptrCast(callback), .ml_flags = py.METH_VARARGS | py.METH_KEYWORDS, .ml_doc = doc };
}

/// Parse one required str argument and return a borrowed reference.
pub fn stringArg(args: Object, kwargs: Object, comptime function: [:0]const u8, comptime name: [:0]const u8) Object {
    const names = [_][*c]u8{ @constCast(name.ptr), null };
    var value: Object = null;
    if (py.PyArg_ParseTupleAndKeywords(args, kwargs, "U:" ++ function, &names, &value) == 0) return null;
    return value;
}

// In CPython 3.13 these accessors are macros over C bitfields. Only use
// this layout on little-endian targets with the expected 32-bit state.
const use_macros = py.PY_MAJOR_VERSION == 3 and py.PY_MINOR_VERSION == 13 and
    py.PY_LITTLE_ENDIAN != 0 and py.pyz_state_size == 4;
const direct_unicode = use_macros or py.PY_MINOR_VERSION >= 14;

const Unicode313 = struct {
    // First byte of PyASCIIObject.state in CPython 3.13 and 3.13t.
    const State = packed struct(u8) {
        interned: u2,
        kind: u3,
        compact: bool,
        ascii: bool,
        statically_allocated: bool,
    };

    // PyUnicode_IS_ASCII, PyUnicode_KIND and PyUnicode_GET_LENGTH.
    fn view(text: Object) Unicode {
        const base: [*]const u8 = @ptrCast(text);
        const state: State = @bitCast(@atomicLoad(u8, &base[py.pyz_state_offset], .monotonic));
        if (state.ascii) return .ascii;
        const length: *align(1) const Count = @ptrCast(base + py.pyz_length_offset);
        return Unicode.fromData(state.kind, data(base, state), @intCast(length.*));
    }

    // PyUnicode_DATA: compact strings store their payload inline, while
    // str subclasses can own a separate buffer through data.any.
    fn data(base: [*]const u8, state: State) [*]const u8 {
        // The ASCII case was handled before looking up the data.
        if (state.compact) return base + py.pyz_compact_size;
        const ptr: *align(1) const [*]const u8 = @ptrCast(base + py.pyz_data_offset);
        return ptr.*;
    }
};

pub const Unicode = union(enum) {
    ascii,
    latin1: []const u8,
    ucs2: []const u16,
    ucs4: []const u32,

    /// Keep the input str alive until deinit. Only the fallback owns a copy.
    pub fn init(text: Object) ?Unicode {
        if (use_macros) return Unicode313.view(text);
        const length = py.PyUnicode_GetLength(text);
        if (length < 0) return null;
        const len: usize = @intCast(length);
        if (!direct_unicode) {
            const copy = py.PyUnicode_AsUCS4Copy(text);
            if (copy == null) return null;
            return .{ .ucs4 = copy[0..len] };
        }

        return fromData(py.PyUnicode_KIND(text), @ptrCast(py.PyUnicode_DATA(text).?), len);
    }

    fn fromData(kind: c_int, data: [*]const u8, len: usize) Unicode {
        return switch (kind) {
            py.PyUnicode_1BYTE_KIND => .{ .latin1 = data[0..len] },
            py.PyUnicode_2BYTE_KIND => .{ .ucs2 = @as([*]const u16, @ptrCast(@alignCast(data)))[0..len] },
            py.PyUnicode_4BYTE_KIND => .{ .ucs4 = @as([*]const u32, @ptrCast(@alignCast(data)))[0..len] },
            else => unreachable,
        };
    }

    pub fn deinit(self: Unicode) void {
        if (!direct_unicode) py.PyMem_Free(@constCast(self.ucs4.ptr));
    }
};

pub const stringFromObject = py.PyUnicode_FromObject;

pub const AsciiString = struct {
    object: Object,
    bytes: []u8,

    /// Fill every byte with ASCII, then transfer ownership with finish().
    pub fn create(length: usize) ?AsciiString {
        if (length > std.math.maxInt(Count)) {
            py.PyErr_SetString(py.PyExc_OverflowError, "string is too long");
            return null;
        }
        if (!direct_unicode) {
            const data = py.PyMem_Malloc(length) orelse {
                _ = py.PyErr_NoMemory();
                return null;
            };
            return .{ .object = null, .bytes = @as([*]u8, @ptrCast(data))[0..length] };
        }
        const obj = py.PyUnicode_New(@intCast(length), 127);
        if (obj == null) return null;
        // PyUnicode_New(..., 127) always creates a compact ASCII string.
        const data: [*]u8 = if (use_macros)
            @as([*]u8, @ptrCast(obj)) + py.pyz_ascii_size
        else
            @ptrCast(py.PyUnicode_DATA(obj).?);
        return .{ .object = obj, .bytes = data[0..length] };
    }

    pub fn finish(self: AsciiString) Object {
        if (direct_unicode) return self.object;
        defer py.PyMem_Free(self.bytes.ptr);
        return py.PyUnicode_DecodeASCII(self.bytes.ptr, @intCast(self.bytes.len), null);
    }
};
