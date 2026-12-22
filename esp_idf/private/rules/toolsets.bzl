"""Selected SDK execution bindings and toolset declarations."""

load("//esp_idf/toolchains:execution.bzl", "ESP_IDF_EXECUTION_TYPE")
load(":providers.bzl", "EspIdfToolsetInfo")

def _esp_idf_toolset_impl(ctx):
    roots = {name: target[DefaultInfo].files.to_list()[0].dirname for target, name in ctx.attr.roots.items()}
    environment = {}
    for name, variables in json.decode(ctx.attr.export_vars).items():
        for key, value in variables.items():
            if key in environment or key in ["PATH", "HOME", "PYTHONPATH", "PYTHON", "IDF_PATH", "IDF_TARGET", "IDF_TOOLS_PATH", "SOURCE_DATE_EPOCH"]:
                fail("Conflicting SDK tool environment: " + key)
            environment[key] = value.replace("${TOOL_PATH}", roots[name])
    return [EspIdfToolsetInfo(compiler = ctx.file.compiler, cmake = ctx.file.cmake, ninja = ctx.file.ninja, files = depset(ctx.files.files), compiler_files = depset(ctx.files.compiler_files) if ctx.attr.compiler_files else depset(ctx.files.files), environment = environment, host = ctx.attr.host, contract = json.decode(ctx.attr.contract))]

esp_idf_toolset = rule(implementation = _esp_idf_toolset_impl, attrs = {
    "compiler": attr.label(mandatory = True, allow_single_file = True, cfg = "exec"),
    "cmake": attr.label(mandatory = True, allow_single_file = True, cfg = "exec"),
    "ninja": attr.label(mandatory = True, allow_single_file = True, cfg = "exec"),
    "files": attr.label_list(allow_files = True, cfg = "exec"),
    "compiler_files": attr.label_list(allow_files = True, cfg = "exec"),
    "roots": attr.label_keyed_string_dict(allow_files = True, cfg = "exec"),
    "export_vars": attr.string(default = "{}"),
    "host": attr.string(mandatory = True),
    "contract": attr.string(default = "{}"),
})

def esp_idf_bind_sdk(ctx, source, chip):
    """Bind one declared SDK/chip to selected worker capabilities.

    Args:
        ctx: Config rule context with the SDK execution toolchain.
        source: Explicit SDK source provider.
        chip: Chip established by the image transition or explicit flag.

    Returns:
        Source identity plus complete selected runtime/toolset bindings.
    """
    selected = ctx.toolchains[ESP_IDF_EXECUTION_TYPE]
    key = source.identity + "|" + chip
    if source.identity not in selected.runtimes or key not in selected.toolsets:
        fail("SDK has no matching compiler/CMake/Python runtime for execution host " + selected.host + ": " + source.identity + " chip " + chip)
    return struct(root = source.root, files = source.files, identity = source.identity, release = source.release, runtime_key = source.identity, import_key = selected.imports[source.identity], python_metadata = selected.python_metadata.get(source.identity, ""), tools = getattr(selected, "all_toolsets", {key: {selected.host: selected.toolsets[key]}})[key])
