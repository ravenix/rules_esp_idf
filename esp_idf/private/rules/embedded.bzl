"""Context-independent embedded declarations and image-bound assembly producers."""

load(":actions.bzl", "esp_idf_build_action")
load(":providers.bzl", "EspIdfDeclarationInfo")

def _esp_idf_embed_impl(ctx):
    source = ctx.file.src
    if source.is_directory:
        fail("Embedded resource requires exactly one regular File: " + str(ctx.attr.src.label))
    logical = ctx.attr.logical_name or source.basename
    if not logical or logical.startswith("/") or "\\" in logical or ":" in logical or ".." in logical.split("/"):
        fail("Embedded resource requires a relative logical name: " + logical)
    key = str(ctx.label)
    node = dict(type = "embedded", name = ctx.label.name, deps = [], embedded = dict(source = source.path, logical_name = logical, text = getattr(ctx.attr, "mode", "text") == "text"))
    files = depset([source])
    return [EspIdfDeclarationInfo(roots = [key], nodes = {key: node}, files = files, manifests = {}, imports = {}), DefaultInfo(files = files)]

esp_idf_embed = rule(
    implementation = _esp_idf_embed_impl,
    doc = "Declare one BINARY or NUL-terminated TEXT resource, consumed through component or image dependencies.",
    attrs = {
        "src": attr.label(mandatory = True, allow_single_file = True, doc = "One regular source or generated File; directories are unsupported."),
        "mode": attr.string(default = "binary", values = ["binary", "text"], doc = "TEXT appends one NUL, excluded from the length symbol."),
        "logical_name": attr.string(doc = "Relative upstream symbol basename; empty uses the source File's basename."),
    },
)

def esp_idf_configuration_declarations(nodes, roots):
    """Project configuration semantics without pure embedded nodes or edges.

    Args:
        nodes: Complete native declaration graph.
        roots: Declared configuration roots.

    Returns:
        Nodes/roots used by Configure; payloads and resource-only graph edits
        remain compile/link concerns.
    """
    projected = {}
    for key, node in nodes.items():
        if node["type"] == "embedded":
            continue
        item = {field: node[field] for field in ["type", "kconfig_conditions", "manifests", "local_manifests", "identity", "name", "all_components", "candidates", "sdk"] if field in node}
        for field in ["deps", "local_deps"]:
            if field in node:
                dependencies = [dep for dep in node[field] if dep not in nodes or nodes[dep]["type"] != "embedded"]
                if dependencies or field == "deps":
                    item[field] = dependencies
        projected[key] = item
    return struct(nodes = projected, roots = [key for key in roots if key not in nodes or nodes[key]["type"] != "embedded"])

def esp_idf_embedded_actions(ctx, configuration, nodes, files):
    """Emit stable regular ASM Files using the selected image worker runtime.

    Args:
        ctx: Owning image's rule context.
        configuration: Selected SDK/chip build configuration.
        nodes: Complete graph, including inactive resource candidates.
        files: Complete declared native input depsets.

    Returns:
        Graph with generated ASM sources and the generated Files. Planning
        selects active archives and rejects active symbol collisions.
    """
    declared = {file.path: file for file in depset(transitive = files).to_list()}
    result, outputs, identities = dict(nodes), [], {}
    for key, declaration in nodes.items():
        if declaration["type"] != "embedded":
            continue
        resource = declaration["embedded"]
        identity = repr([key, resource["source"], resource["logical_name"], resource["text"]])
        token = str(hash(identity)).replace("-", "n") + "_" + str(hash("esp_idf/embed/" + identity)).replace("-", "n")
        if token in identities and identities[token] != identity:
            fail("Embedded resource identity collision: " + key)
        identities[token] = identity
        source = declared.get(resource["source"])
        if source == None:
            fail("Embedded resource must name one declared File: " + resource["source"])
        output = ctx.actions.declare_file(ctx.label.name + "/embedded/" + token + ".S")
        esp_idf_build_action(ctx, configuration, "embed", dict(resource, output = output.path), [source], [output], "EspIdfEmbedData")
        result[key] = dict(declaration, srcs = [output.path])
        outputs.append(output)
    return struct(nodes = result, files = depset(outputs))
