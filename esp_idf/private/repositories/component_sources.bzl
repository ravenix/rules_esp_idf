"""SDK-independent, read-only source views for explicitly anchored components."""

load(":source_files.bzl", "esp_idf_export_sources", "esp_idf_source_inventory")

def _esp_idf_source_view_impl(ctx):
    anchor = ctx.path(ctx.attr.root)
    if not anchor.exists or anchor.is_dir:
        fail("Source anchor must be an existing file: " + str(ctx.attr.root))
    root = anchor.dirname.realpath
    if ctx.attr.subdir:
        if ctx.attr.subdir.startswith("/") or ".." in ctx.attr.subdir.split("/") or "\\" in ctx.attr.subdir or ":" in ctx.attr.subdir:
            fail("Source subdir must stay within the explicitly declared root")
        root = root.get_child(ctx.attr.subdir)
    if not root.is_dir:
        fail("Declared source root is not a directory: " + str(root))
    ctx.watch_tree(root)

    # Build a flat source-only package. Source BUILD boundaries remain intact in
    # the original repository; no symlinked directory or foreign BUILD is edited.
    files = esp_idf_source_inventory(root, respect_packages = False)
    for relative in files:
        ctx.symlink(root.get_child(relative), relative)
    esp_idf_export_sources(ctx, files = files)
    return ctx.repo_metadata(reproducible = False)

esp_idf_source_repository = repository_rule(
    implementation = _esp_idf_source_view_impl,
    attrs = {
        "root": attr.label(mandatory = True, allow_single_file = True, doc = "Existing source anchor; its directory is the explicitly selected source root."),
        "subdir": attr.string(doc = "Explicit component subdirectory within the anchored root."),
    },
)

def esp_idf_component_source(root, shared, subdir = "", anchor = None):
    """Share one source view across SDKs without inspecting trees in an extension.

    Args:
        root: Explicit original source anchor label.
        shared: Extension-owned registry of shared repositories.
        subdir: Explicit subdirectory within the anchored directory.
        anchor: Filename to expose as the component anchor (defaults to root's basename).

    Returns:
        Source-view label and original-root provenance for the CMake importer.
    """
    label = str(root)
    package, name = label.rsplit(":", 1)
    directory = name.rsplit("/", 1)[0] if "/" in name else ""
    identity = package + ":" + "/".join([part for part in [directory, subdir] if part])
    name = "esp_sources_" + str(hash(identity)).replace("-", "n") + "_" + str(hash("esp_idf/source/" + identity)).replace("-", "n")
    if name in shared:
        if shared[name] != identity:
            fail("Source repository identity collision: " + identity)
    else:
        esp_idf_source_repository(name = name, root = root, subdir = subdir)
        shared[name] = identity
    return struct(label = "@" + name + "//:" + (anchor or label.rsplit("/", 1)[-1].rsplit(":", 1)[-1]), origin = root, subdir = subdir)

def esp_idf_record_source_origin(origins, source, token):
    """Record typed original anchors without reading source inventories in MODULE.

    Args:
        origins: Mapping from original labels to logical-root provenance records.
        source: Shared source-view registration.
        token: Importer's existing stable logical source token.
    """
    origins.setdefault(str(source.origin), []).append(dict(token = token, subdir = source.subdir))
