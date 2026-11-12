"""SDK/source declarations without execution or Python dependencies."""

load(":declarations.bzl", "esp_idf_dependency_group_rule")
load(":providers.bzl", "EspIdfSdkSourceInfo")

def _esp_idf_sdk_impl(ctx):
    return [EspIdfSdkSourceInfo(root = ctx.file.root, files = depset(ctx.files.files), identity = str(ctx.label), release = ctx.attr.release)]

esp_idf_sdk_sources = rule(implementation = _esp_idf_sdk_impl, attrs = {
    "root": attr.label(mandatory = True, allow_single_file = True),
    "files": attr.label_list(allow_files = True),
    "release": attr.string(mandatory = True),
})

esp_idf_dependency_group = esp_idf_dependency_group_rule()
