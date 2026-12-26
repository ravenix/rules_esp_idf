"""SDK-free tools and provenance for production BUILD-rule analysis."""

load("//esp_idf:providers.bzl", "EspIdfSdkSourceInfo", "EspIdfToolsetInfo")

def _esp_idf_fixture_sdk_impl(ctx):
    return [EspIdfSdkSourceInfo(root = ctx.file.root, files = depset([ctx.file.root] + ctx.files.files), release = "fixture-release", identity = ctx.attr.identity)]

esp_idf_fixture_sdk = rule(implementation = _esp_idf_fixture_sdk_impl, attrs = {"root": attr.label(allow_single_file = True), "files": attr.label_list(allow_files = True), "tool": attr.label(allow_single_file = True), "identity": attr.string(default = "fixture-sdk")})

def _esp_idf_fixture_runtime_impl(ctx):
    runtime = struct(executable = ctx.file.tool, arguments = [ctx.file.lock.path], lock = ctx.file.lock, files = depset([ctx.file.tool, ctx.file.lock]))
    toolset = EspIdfToolsetInfo(compiler = ctx.file.tool, cmake = ctx.file.tool, ninja = ctx.file.tool, files = depset([ctx.file.tool]), environment = {}, host = "linux-amd64", contract = {})
    return [platform_common.ToolchainInfo(python_metadata = {}, toolsets = {identity + "|" + chip: toolset for identity in ["fixture-sdk", "foreign-sdk"] for chip in ["fixture", "other"]}, imports = {"fixture-sdk": "fixture", "foreign-sdk": "fixture"}, runtimes = {"fixture-sdk": runtime, "foreign-sdk": runtime}, security_runtimes = {"fixture-sdk": runtime, "foreign-sdk": runtime}, host = "linux-amd64", path_separator = ":")]

esp_idf_fixture_runtime = rule(implementation = _esp_idf_fixture_runtime_impl, attrs = {"tool": attr.label(allow_single_file = True), "lock": attr.label(allow_single_file = True)})
