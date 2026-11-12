"""SDK-bound toolset selection requests; shared installation belongs to the SDK."""

load("//esp_idf/private/repositories:extension_metadata.bzl", "esp_idf_extension_metadata")
load("//esp_idf/private/repositories:sdk_metadata.bzl", "esp_idf_read_sdk")
load("//esp_idf/private/repositories:tool_selection.bzl", "esp_idf_select_toolset", "esp_idf_toolset_request")

def esp_idf_declare_toolset(ctx, name, sdk, chip, host = "", versions = {}):
    """Export a request; the SDK extension owns shared materialization.

    Args:
        ctx: Bazel rule, repository or module-extension context.
        name: Name of the target declared in the current package.
        sdk: Direct SDK repository anchor @<sdk>//:sdk.
        chip: Chip used by this declaration.
        host: Host used by this declaration.
        versions: Versions used by this declaration.
    """
    esp_idf_toolset_request(name = name, request = json.encode(esp_idf_select_toolset(ctx, esp_idf_read_sdk(ctx, sdk).label, chip, host, versions)))

def _esp_idf_extension_impl(ctx):
    names = {}
    for module in ctx.modules:
        for tag in module.tags.toolset:
            if tag.name in names:
                fail("Duplicate ESP-IDF toolset: " + tag.name)
            names[tag.name] = True
            esp_idf_declare_toolset(ctx, tag.name, tag.sdk, tag.chip, tag.host, tag.versions)
    return esp_idf_extension_metadata(ctx, reproducible = True, tags = "toolset")

esp_idf_tools = module_extension(
    implementation = _esp_idf_extension_impl,
    os_dependent = True,
    arch_dependent = True,
    tag_classes = {"toolset": tag_class(attrs = {
        "name": attr.string(mandatory = True, doc = "Name of the generated toolset selection repository."),
        "sdk": attr.label(mandatory = True, doc = "Direct SDK repository anchor @<sdk>//:sdk."),
        "chip": attr.string(mandatory = True, doc = "SDK chip identifier; selected once during module setup."),
        "host": attr.string(mandatory = True, doc = "Explicit host identifier or local policy; no environment override."),
        "versions": attr.string_dict(doc = "Optional exact per-tool versions overriding recommended manifest entries."),
    })},
)
