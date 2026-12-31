//! Reusable CPython bindings. No application-specific imports.
const std = @import("std");
const py = @import("py");

pub const Object = [*c]py.PyObject;
pub const Count = py.Py_ssize_t;
const FastCall = if (@hasDecl(py, "PyCFunctionFast")) py.PyCFunctionFast else py._PyCFunctionFast;
const FastCallKeywords = if (@hasDecl(py, "PyCFunctionFastWithKeywords")) py.PyCFunctionFastWithKeywords else py._PyCFunctionFastWithKeywords;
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
    comptime optional: [:0]const u8,
    comptime callback: fn (Object) Object,
    comptime doc: [:0]const u8,
) py.PyMethodDef {
    const Wrapper = struct {
        fn call(module: Object, args: [*c]const Object, nargs: Count, names: Object) callconv(.c) Object {
            const nkeys = if (names == null) 0 else py.PyTuple_Size(names);
            if (nargs == 1 and nkeys == 0) return callback(args[0]);
            if (nargs == 0 and nkeys == 1 and py.PyUnicode_CompareWithASCIIString(py.PyTuple_GetItem(names, 0), param) == 0)
                return callback(args[0]);
            // Only the extended keyword interface needs a Python adapter.
            if (nkeys != 0) {
                const adapter = py.PyObject_GetAttrString(module, "_configured_" ++ name);
                if (adapter == null) return null;
                defer decref(adapter);
                return py.PyObject_Vectorcall(adapter, args, @intCast(nargs), names);
            }
            return typeError(name ++ "() requires exactly one argument: " ++ param);
        }
    };
    const method: FastCallKeywords = Wrapper.call;
    return .{
        .ml_name = name,
        .ml_meth = @ptrCast(method),
        .ml_flags = py.METH_FASTCALL | py.METH_KEYWORDS,
        .ml_doc = name ++ "($module, /, " ++ param ++ optional ++ ")\n--\n\n" ++ doc,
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

pub fn isBytesLike(obj: Object) bool {
    const cls = objectType(obj);
    defer if (free_threaded) decref(@ptrCast(cls));
    return py.PyType_IsSubtype(cls, &py.PyBytes_Type) != 0 or py.PyType_IsSubtype(cls, &py.PyByteArray_Type) != 0;
}

/// Borrows the input for its lifetime. Exact lists and tuples have a known
/// size. Subclasses and other iterables use the Python iterator protocol.
pub const Iterator = struct {
    source: Object,
    length: ?Count,
    index: Count = 0,
    kind: enum { list, tuple, iterator },

    pub fn init(items: Object) ?Iterator {
        const cls = objectType(items);
        defer if (free_threaded) decref(@ptrCast(cls));
        if (cls == &py.PyList_Type or cls == &py.PyTuple_Type) {
            const length = py.PySequence_Size(items);
            if (length < 0) return null;
            return .{
                .source = items,
                .length = length,
                .kind = if (cls == &py.PyList_Type) .list else .tuple,
            };
        }
        const iter = py.PyObject_GetIter(items);
        if (iter == null) return null;
        return .{ .source = iter, .length = null, .kind = .iterator };
    }

    pub fn deinit(self: Iterator) void {
        if (self.kind == .iterator) decref(self.source);
    }

    /// Return a new reference, or null on exhaustion or a Python exception.
    pub fn next(self: *Iterator) Object {
        if (self.kind == .iterator) return py.PyIter_Next(self.source);
        if (self.index == self.length.?) return null;
        const i = self.index;
        self.index += 1;
        return if (@hasDecl(py, "PyList_GetItemRef") and self.kind == .list)
            py.PyList_GetItemRef(self.source, i)
        else
            py.PySequence_GetItem(self.source, i);
    }
};

pub fn errorOccurred() bool {
    return py.PyErr_Occurred() != null;
}

/// Owns a private list until finish(). A known length allows direct slot
/// initialization, equivalent to PyList_SET_ITEM on a fresh list.
pub const ListBuilder = struct {
    object: Object,
    length: ?Count,
    index: Count = 0,

    pub fn init(length: ?Count) ?ListBuilder {
        const obj = py.PyList_New(length orelse 0);
        if (obj == null) return null;
        return .{ .object = obj, .length = length };
    }

    pub fn deinit(self: ListBuilder) void {
        if (self.object != null) decref(self.object);
    }

    /// Consume a new reference, including on failure.
    pub fn appendOwned(self: *ListBuilder, value: Object) bool {
        if (self.length) |length| {
            std.debug.assert(self.index < length);
            const list: *py.PyListObject = @ptrCast(self.object);
            list.ob_item[@intCast(self.index)] = value;
            self.index += 1;
            return true;
        }
        defer decref(value);
        return py.PyList_Append(self.object, value) == 0;
    }

    pub fn finish(self: *ListBuilder) Object {
        if (self.length) |length| std.debug.assert(self.index == length);
        const obj = self.object;
        self.object = null;
        return obj;
    }
};

// In CPython 3.10–3.13 these accessors are macros over C bitfields. Only use
// this layout on little-endian targets with the expected 32-bit state.
const use_macros = py.PY_MAJOR_VERSION == 3 and py.PY_MINOR_VERSION <= 13 and
    py.PY_LITTLE_ENDIAN != 0 and py.pyz_state_size == 4;
const direct_unicode = use_macros or py.PY_MINOR_VERSION >= 14;

const UnicodeLayout = struct {
    // The high bit changed from ready to statically_allocated in 3.12.
    const State = packed struct(u8) {
        interned: u2,
        kind: u3,
        compact: bool,
        ascii: bool,
        ready_or_static: bool,
    };

    // PyUnicode_IS_ASCII, PyUnicode_KIND and PyUnicode_GET_LENGTH.
    fn view(text: Object) ?Unicode {
        const base: [*]const u8 = @ptrCast(text);
        var state: State = @bitCast(@atomicLoad(u8, &base[py.pyz_state_offset], .monotonic));
        if (py.PY_MINOR_VERSION < 12 and !state.ready_or_static) {
            // Legacy strings must materialize their canonical representation first.
            if (py._PyUnicode_Ready(text) < 0) return null;
            state = @bitCast(base[py.pyz_state_offset]);
        }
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
        if (use_macros) return UnicodeLayout.view(text);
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

    pub fn discard(self: AsciiString) void {
        if (direct_unicode) decref(self.object) else py.PyMem_Free(self.bytes.ptr);
    }

    pub fn finish(self: AsciiString) Object {
        if (direct_unicode) return self.object;
        defer py.PyMem_Free(self.bytes.ptr);
        return py.PyUnicode_DecodeASCII(self.bytes.ptr, @intCast(self.bytes.len), null);
    }
};

/// Register an internal positional-only function with checked arity.
pub fn positional(comptime name: [:0]const u8, comptime arity: usize, comptime callback: fn ([]const Object) Object) py.PyMethodDef {
    const Wrapper = struct {
        fn call(_: Object, args: [*c]const Object, nargs: Count) callconv(.c) Object {
            if (nargs != arity) return typeError("wrong argument count for " ++ name);
            return callback(args[0..arity]);
        }
    };
    const method: FastCall = Wrapper.call;
    return .{ .ml_name = name, .ml_meth = @ptrCast(method), .ml_flags = py.METH_FASTCALL };
}

pub fn valueError(message: [:0]const u8) Object {
    py.PyErr_SetString(py.PyExc_ValueError, message);
    return null;
}

pub fn bufferError(message: [:0]const u8) Object {
    py.PyErr_SetString(py.PyExc_BufferError, message);
    return null;
}

pub fn encodingError(encoding: [:0]const u8, text: Object, index: usize, reason: [:0]const u8) Object {
    const start: Count = @intCast(index);
    const exc = py.PyObject_CallFunction(py.PyExc_UnicodeEncodeError, "sOnns", encoding.ptr, text, start, start + 1, reason.ptr);
    if (exc != null) {
        py.PyErr_SetObject(py.PyExc_UnicodeEncodeError, exc);
        decref(exc);
    }
    return null;
}

pub const noMemory = py.PyErr_NoMemory;
pub const integer = py.PyLong_FromSize_t;

pub fn enumValue(comptime T: type, obj: Object) ?T {
    const n = py.PyLong_AsLong(obj);
    if (n == -1 and errorOccurred()) return null;
    if (std.enums.fromInt(T, n)) |tag| return tag;
    _ = valueError("invalid option");
    return null;
}

pub fn asciiView(text: Object) ?[]const u8 {
    var size: Count = undefined;
    const data = py.PyUnicode_AsUTF8AndSize(text, &size);
    if (data == null) return null;
    return data[0..@intCast(size)];
}

pub const Encoded = struct {
    object: Object,
    bytes: []const u8,
    chars: usize,

    pub fn init(text: Object) ?Encoded {
        if (!isString(text)) {
            _ = typeError("expected a str");
            return null;
        }
        const obj = py.PyUnicode_AsEncodedString(text, "utf-8", "surrogatepass");
        if (obj == null) return null;
        return .{ .object = obj, .bytes = py.PyBytes_AsString(obj)[0..@intCast(py.PyBytes_Size(obj))], .chars = @intCast(py.PyUnicode_GetLength(text)) };
    }

    pub fn deinit(self: Encoded) void {
        decref(self.object);
    }
};

pub const Bytes = struct {
    object: Object,
    bytes: []u8,

    pub fn create(size: usize) ?Bytes {
        if (size > std.math.maxInt(Count)) {
            _ = noMemory();
            return null;
        }
        const obj = py.PyBytes_FromStringAndSize(null, @intCast(size));
        if (obj == null) return null;
        return .{ .object = obj, .bytes = py.PyBytes_AsString(obj)[0..size] };
    }
};

pub fn decode(bytes: []const u8) Object {
    return py.PyUnicode_DecodeUTF8(bytes.ptr, @intCast(bytes.len), "surrogatepass");
}

pub const Buffer = struct {
    view: py.Py_buffer,

    pub fn acquire(obj: Object) ?Buffer {
        var buffer: Buffer = undefined;
        if (py.PyObject_GetBuffer(obj, &buffer.view, py.PyBUF_WRITABLE) < 0) return null;
        return buffer;
    }

    pub fn bytes(self: *Buffer) []u8 {
        if (self.view.len == 0) return &.{};
        return @as([*]u8, @ptrCast(self.view.buf.?))[0..@intCast(self.view.len)];
    }

    pub fn release(self: *Buffer) void {
        py.PyBuffer_Release(&self.view);
    }
};

pub fn none() Object {
    if (@hasDecl(py, "Py_GetConstant")) return py.Py_GetConstant(py.Py_CONSTANT_NONE);
    py.Py_IncRef(py.Py_None());
    return py.Py_None();
}

pub fn isNone(obj: Object) bool {
    if (@hasDecl(py, "Py_GetConstantBorrowed")) return obj == py.Py_GetConstantBorrowed(py.Py_CONSTANT_NONE);
    return obj == py.Py_None();
}

pub fn pair(obj: Object) ?[2]Object {
    const cls = objectType(obj);
    defer if (free_threaded) decref(@ptrCast(cls));
    if (cls != &py.PyTuple_Type or py.PyTuple_Size(obj) != 2) {
        _ = typeError("expected a two-item tuple");
        return null;
    }
    return .{ py.PyTuple_GetItem(obj, 0), py.PyTuple_GetItem(obj, 1) };
}

/// Store a native resource in a Python-owned capsule. The resource's
/// destroy method must not call Python or raise an exception.
pub fn Capsule(comptime T: type, comptime name: [:0]const u8) type {
    return struct {
        pub fn create(ptr: *T) Object {
            return py.PyCapsule_New(ptr, name, release);
        }
        pub fn get(obj: Object) ?*T {
            return @ptrCast(@alignCast(py.PyCapsule_GetPointer(obj, name) orelse return null));
        }
        fn release(obj: Object) callconv(.c) void {
            if (get(obj)) |ptr| ptr.destroy();
        }
    };
}

/// A detached section may only access pinned, immutable input or private output.
pub const detach = py.PyEval_SaveThread;
pub const attach = py.PyEval_RestoreThread;

pub fn countPair(start: usize, end: usize) Object {
    return py.Py_BuildValue("(nn)", @as(Count, @intCast(start)), @as(Count, @intCast(end)));
}

/// Take ownership of both arguments.
pub fn tupleOwned(first: Object, second: Object) Object {
    return py.Py_BuildValue("(NN)", first, second);
}

pub fn nonnegativeCount(obj: Object) ?usize {
    const n = py.PyLong_AsSsize_t(obj);
    if (n >= 0) return @intCast(n);
    if (!errorOccurred()) _ = valueError("expected a non-negative integer");
    return null;
}

pub fn substring(text: Object, start: usize, end: usize) Object {
    return py.PyUnicode_Substring(text, @intCast(start), @intCast(end));
}

pub fn boolean(value: bool) Object {
    return py.PyBool_FromLong(@intFromBool(value));
}
