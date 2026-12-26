"""Bounded SDK Unity source projection and ordinary host C/C++ libraries."""

load("@rules_cc//cc:cc_library.bzl", "cc_library")
load("//esp_idf/private/rules:providers.bzl", "EspIdfSdkSourceInfo")

# Origin: components/unity and esp_common public headers in the selected SDK.
# Rationale: explicit membership avoids the full SDK becoming a compiler input.
_ESP_IDF_UNITY_FILES = {
    "components/unity/unity/src/unity.c": "unity.c",
    "components/unity/unity/src/unity.h": "include/unity.h",
    "components/unity/unity/src/unity_internals.h": "include/unity_internals.h",
    "components/unity/include/unity_test_runner.h": "include/unity_test_runner.h",
    "components/esp_common/include/esp_err.h": "include/esp_err.h",
    "components/esp_common/include/esp_compiler.h": "include/esp_compiler.h",
}

def _esp_idf_unity_sources_impl(ctx):
    sdk = ctx.attr.sdk[EspIdfSdkSourceInfo]
    prefix = sdk.root.dirname + "/"
    selected = {file.path[len(prefix):]: file for file in sdk.files.to_list() if file.path.startswith(prefix) and file.path[len(prefix):] in _ESP_IDF_UNITY_FILES}
    sources, headers = [], []
    for path, logical in _ESP_IDF_UNITY_FILES.items():
        if path not in selected:
            fail("SDK Unity host support requires declared source: " + path)
        output = ctx.actions.declare_file(ctx.label.name + "/" + logical)
        ctx.actions.symlink(output = output, target_file = selected[path])
        (headers if logical.startswith("include/") else sources).append(output)
    for file in ctx.files._profile:
        output = ctx.actions.declare_file(ctx.label.name + "/include/" + file.basename)
        ctx.actions.symlink(output = output, target_file = file)
        headers.append(output)
    return [DefaultInfo(files = depset(sources + headers)), OutputGroupInfo(c_sources = depset(sources), headers = depset(headers))]

esp_idf_unity_sources = rule(
    implementation = _esp_idf_unity_sources_impl,
    attrs = {
        "sdk": attr.label(mandatory = True, providers = [EspIdfSdkSourceInfo]),
        "_profile": attr.label_list(default = [Label(":unity_config.h"), Label(":sdkconfig.h")], allow_files = True),
    },
)

def esp_idf_unity_library(name, sdk, visibility = None):
    """Compile selected SDK sources with an explicit, chip-independent host profile.

    Args:
        name: Framework library target name.
        sdk: Explicit SDK source provider label.
        visibility: Ordinary target visibility, inherited when omitted.
    """
    projection = name + "_files"
    esp_idf_unity_sources(name = projection, sdk = sdk, testonly = True, visibility = ["//visibility:private"])
    native.filegroup(name = name + "_c", srcs = [":" + projection], output_group = "c_sources", testonly = True, visibility = ["//visibility:private"])
    native.filegroup(name = name + "_headers", srcs = [":" + projection], output_group = "headers", testonly = True, visibility = ["//visibility:private"])
    cc_library(
        name = name,
        srcs = [":" + name + "_c", Label(":unity_output.c"), Label(":unity_registry.c")],
        textual_hdrs = [Label(":unity_host.h")],
        hdrs = [":" + name + "_headers"],
        includes = [projection + "/include"],
        defines = ["UNITY_INCLUDE_CONFIG_H"],
        tags = ["block-network"],
        testonly = True,
        visibility = visibility,
    )

def esp_idf_unity_main(name, unity, visibility = None):
    """Optional SDK registration runner, separate from the framework library.

    Args:
        name: Runner library target name.
        unity: Matching SDK framework library label.
        visibility: Ordinary target visibility, inherited when omitted.
    """
    cc_library(
        name = name,
        srcs = [Label(":unity_main.c")],
        deps = [unity],
        tags = ["block-network"],
        testonly = True,
        visibility = visibility,
    )
