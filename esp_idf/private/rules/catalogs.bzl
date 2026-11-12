"""Configuration-independent component candidate catalogs."""

load(":providers.bzl", "EspIdfComponentCatalogInfo")

def _esp_idf_catalog_impl(ctx):
    candidates = {}
    for target, payload in ctx.attr.records.items():
        manifest = target[DefaultInfo].files.to_list()
        if len(manifest) != 1:
            fail("Component candidate anchor must be one manifest File")
        for item in json.decode(payload):
            key = item.pop("key")
            candidates[key] = dict(item, path = manifest[0].path)
    catalog = ctx.actions.declare_file("_esp_idf_internal/" + ctx.label.name + "/catalog.json")
    ctx.actions.write(catalog, json.encode(dict(schema = 1, candidates = candidates, provided = ctx.attr.provided, bindings = json.decode(ctx.attr.bindings), environment = ctx.attr.environment)))
    roots = {}
    for target, name in ctx.attr.roots.items():
        entries = target[DefaultInfo].files.to_list()
        if len(entries) != 1 or entries[0].is_directory:
            fail("Component root requires one manifest File: " + str(target.label))
        roots[str(entries[0].owner)] = struct(file = entries[0], name = name, label = str(target.label))
    files = depset([item.file for item in roots.values()] + [catalog] + ctx.files.sources + [file for target in ctx.attr.records for file in target[DefaultInfo].files.to_list()])
    return [EspIdfComponentCatalogInfo(catalog = catalog, files = files, roots = roots, release = ctx.attr.release, runtime_key = ctx.attr.runtime_key), DefaultInfo(files = files)]

esp_idf_component_catalog = rule(implementation = _esp_idf_catalog_impl, attrs = {
    "records": attr.label_keyed_string_dict(allow_files = True),
    "bindings": attr.string(default = "{}"),
    "release": attr.string(mandatory = True),
    "runtime_key": attr.string(mandatory = True),
    "roots": attr.label_keyed_string_dict(allow_files = True),
    "sources": attr.label_list(allow_files = True),
    "provided": attr.string_dict(),
    "environment": attr.string_dict(),
})
