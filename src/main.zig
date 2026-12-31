const pyz = @import("python.zig");
const api = @import("text_unidecodez").PythonApi(pyz);

const native = pyz.Module("text_unidecodez._native", &.{
    pyz.positional("_field", 2, api.field),
    pyz.positional("_name", 1, api.name),
    pyz.positional("_lookup", 1, api.lookupName),
    pyz.positional("_label", 2, api.label),
    pyz.positional("_translate", 2, api.translate),
    pyz.positional("_scan", 2, api.scan),
    pyz.positional("_slugify", 4, api.slugify),
    pyz.positional("_parallel", 6, api.parallel),
    pyz.positional("_compile", 1, api.compileDictionary),
    pyz.positional("_convert", 7, api.convert),
    pyz.singleArgMethod("unidecode", "txt", ", *, errors='compat', replacement='?', normalize=None, emoji=False", api.unidecode, "Transliterate a Unicode string to ASCII."),
    pyz.singleArgMethod("unidecode_batch", "texts", ", *, errors='compat', replacement='?', normalize=None, workers=1, emoji=False", api.unidecodeBatch, "Transliterate an iterable of strings and return a list in input order."),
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
