const pyz = @import("python.zig");
const api = @import("text_unidecodez").PythonApi(pyz);

const native = pyz.Module("text_unidecodez._native", &.{
    pyz.singleArgMethod("unidecode", "txt", api.unidecode, "Transliterate a Unicode string to ASCII."),
    pyz.singleArgMethod("unidecode_batch", "texts", api.unidecodeBatch, "Transliterate an iterable of strings and return a list in input order."),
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
