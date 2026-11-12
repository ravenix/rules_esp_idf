"""Source imports and late-bound SDK/catalog references without execution loads."""

load(":providers.bzl", "EspIdfComponentCatalogInfo", "EspIdfDeclarationInfo", "EspIdfImportInfo")

def _esp_idf_import_impl(ctx):
    if ctx.file.cmake_lists:
        if ctx.attr.sdk_identity or ctx.attr.catalog or ctx.attr.all_components:
            fail("A concrete CMake import cannot also select a source catalog")
        if ctx.file.cmake_lists.basename != "CMakeLists.txt":
            fail("cmake_lists must identify the component's CMakeLists.txt")
        files = depset([ctx.file.cmake_lists] + ctx.files.srcs)
        return [EspIdfImportInfo(name = ctx.attr.component_name or ctx.label.name, identity = ctx.attr.identity, root = ctx.file.cmake_lists, files = files), DefaultInfo(files = files)]
    if bool(ctx.attr.sdk_identity) == bool(ctx.attr.catalog):
        fail("A component reference requires exactly one SDK or component catalog")

    # Managed references bind their native name only after source-aware solving.
    name = ctx.attr.component_name
    key = str(ctx.label)
    node = dict(type = "import", deps = [], identity = ctx.attr.identity, name = name, all_components = ctx.attr.all_components, candidates = ctx.attr.components)
    manifests, files = {}, depset()
    if ctx.attr.sdk_identity:
        node["sdk"] = ctx.attr.sdk_identity
    else:
        sources = ctx.attr.catalog[EspIdfComponentCatalogInfo]
        if len(sources.roots) != 1:
            fail("A managed component reference requires exactly one catalog root")
        for label, root in sources.roots.items():
            node["manifests"] = [label]
            manifests[label] = dict(path = root.file.path, label = label, name = root.name, sources = sources)
        files = depset([root.file for root in sources.roots.values()])
    return [EspIdfDeclarationInfo(roots = [key], nodes = {key: node}, files = files, manifests = manifests, imports = {}), DefaultInfo(files = files)]

esp_idf_import_component = rule(implementation = _esp_idf_import_impl, attrs = {
    "cmake_lists": attr.label(allow_single_file = True),
    "srcs": attr.label_list(allow_files = True),
    "component_name": attr.string(),
    "identity": attr.string(doc = "Full source-resolved identity, including any namespace; concrete imports default to their declared component name."),
    "sdk_identity": attr.string(doc = "SDK source identity for a late-bound builtin reference."),
    "catalog": attr.label(providers = [EspIdfComponentCatalogInfo], doc = "Repository-discovered roots and candidates for a late-bound reference."),
    "all_components": attr.bool(doc = "Select the context's active aggregate instead of one component."),
    "components": attr.string_list(doc = "Configuration-independent candidate names for an SDK aggregate."),
})
