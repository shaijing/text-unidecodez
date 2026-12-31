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

pub fn typeError(message: [:0]const u8) Object {
    py.PyErr_SetString(py.PyExc_TypeError, message);
    return null;
}

/// Register a one-argument function without allocating an argument tuple or dict.
pub fn singleArgMethod(
    comptime name: [:0]const u8,
    comptime param: [:0]const u8,
    comptime callback: fn (Object) Object,
    comptime doc: [:0]const u8,
) py.PyMethodDef {
    const Wrapper = struct {
        fn call(_: Object, args: [*c]const Object, nargs: Count, names: Object) callconv(.c) Object {
            const nkeys = if (names == null) 0 else py.PyTuple_Size(names);
            if (nargs == 1 and nkeys == 0) return callback(args[0]);
            if (nargs == 0 and nkeys == 1 and py.PyUnicode_EqualToUTF8(py.PyTuple_GetItem(names, 0), param) == 1)
                return callback(args[0]);
            return typeError(name ++ "() requires exactly one argument: " ++ param);
        }
    };
    const method: py.PyCFunctionFastWithKeywords = Wrapper.call;
    return .{
        .ml_name = name,
        .ml_meth = @ptrCast(method),
        .ml_flags = py.METH_FASTCALL | py.METH_KEYWORDS,
        .ml_doc = name ++ "($module, /, " ++ param ++ ")\n--\n\n" ++ doc,
    };
}

// Pin mutable heap types on free-threaded builds. Check actual types rather
// than __class__, since Unicode.init reads CPython's native storage.
fn objectType(obj: Object) [*c]py.PyTypeObject {
    return if (free_threaded) @ptrCast(py.PyObject_Type(obj)) else py.Py_TYPE(obj);
}

pub fn isString(obj: Object) bool {
    const cls = objectType(obj);
    defer if (free_threaded) decref(@ptrCast(cls));
    return cls == &py.PyUnicode_Type or py.PyType_IsSubtype(cls, &py.PyUnicode_Type) != 0;
}

/// The callback borrows its argument and returns a new reference.
/// Preallocate for exact builtins. Iterate subclasses and generators normally.
pub fn mapToList(items: Object, comptime callback: fn (Object) Object) Object {
    const cls = objectType(items);
    defer if (free_threaded) decref(@ptrCast(cls));
    if (cls == &py.PyList_Type) return mapSequence(items, true, callback);
    if (cls == &py.PyTuple_Type) return mapSequence(items, false, callback);

    const iter = py.PyObject_GetIter(items);
    if (iter == null) return null;
    defer decref(iter);
    const result = py.PyList_New(0);
    if (result == null) return null;
    while (true) {
        const item = py.PyIter_Next(iter);
        if (item == null) {
            if (py.PyErr_Occurred() == null) return result;
            break;
        }
        defer decref(item);
        const value = callback(item);
        if (value == null) break;
        defer decref(value);
        if (py.PyList_Append(result, value) < 0) break;
    }
    decref(result);
    return null;
}

fn mapSequence(items: Object, comptime is_list: bool, comptime callback: fn (Object) Object) Object {
    const count = py.PySequence_Size(items);
    if (count < 0) return null;
    const result = py.PyList_New(count);
    if (result == null) return null;
    var i: Count = 0;
    while (i < count) : (i += 1) {
        // Pin list elements across the callback. Tuple elements cannot change.
        const item = if (is_list) py.PyList_GetItemRef(items, i) else py.PyTuple_GetItem(items, i);
        if (item == null) break;
        defer if (is_list) decref(item);
        const value = callback(item);
        if (value == null) break;
        // Equivalent to PyList_SET_ITEM for a fresh, unpublished list.
        const list: *py.PyListObject = @ptrCast(result);
        list.ob_item[@intCast(i)] = value;
    } else return result;
    decref(result);
    return null;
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
pub const stringFromOrdinal = py.PyUnicode_FromOrdinal;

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
