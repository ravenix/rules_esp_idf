"""Execution-resolved SDK generators and semantic C++ compiler bindings."""

load("@rules_cc//cc/common:cc_common.bzl", "cc_common")
load("//esp_idf/private/repositories:host_platforms.bzl", "esp_idf_host_platform")
load("//esp_idf/private/rules:compilation_tools.bzl", "EspIdfResponseLaunchInfo")
load("//esp_idf/private/rules:providers.bzl", "EspIdfToolsetInfo")
load("//esp_idf/toolchains:python_tool.bzl", "EspIdfPythonActionInfo")

# Origin: esp_idf/toolchains/BUILD.bazel:execution_type.
# Rationale: One canonical SDK execution toolchain type, resolved by Bazel.
ESP_IDF_EXECUTION_TYPE = Label("//esp_idf/toolchains:execution_type")
EspIdfRuntimeToolsInfo = provider("One SDK generator and its dependency-platform provenance.", fields = {"tool": "Tool belonging to this SDK contract.", "host": "Host belonging to this SDK contract."})

def _esp_idf_runtime_impl(ctx):
    tool = ctx.attr.tool[EspIdfPythonActionInfo]
    if tool.host != ctx.attr.host or tool.release != ctx.attr.release:
        fail("SDK execution tool and selected SDK/host differ")
    result = [EspIdfRuntimeToolsInfo(tool = tool, host = ctx.attr.host)]
    if EspIdfResponseLaunchInfo in ctx.attr.tool:
        result.append(ctx.attr.tool[EspIdfResponseLaunchInfo])
    return result

esp_idf_runtime_tools = rule(implementation = _esp_idf_runtime_impl, attrs = {
    "tool": attr.label(mandatory = True, cfg = "exec", providers = [EspIdfPythonActionInfo]),
    "release": attr.string(mandatory = True),
    "host": attr.string(mandatory = True, doc = "ESP-IDF executable-host identifier, including ARM floating-point ABI."),
})

def _esp_idf_execution_impl(ctx):
    runtimes, response_runtimes, compiler_runtimes, security_runtimes = {}, {}, {}, {}
    for target, key in ctx.attr.runtimes.items():
        runtime = target[EspIdfRuntimeToolsInfo]
        if runtime.host != ctx.attr.host:
            fail("SDK runtime and execution platform differ")
        runtimes[key] = runtime.tool
        if EspIdfResponseLaunchInfo in target:
            response_runtimes[key] = True
            support = target[EspIdfResponseLaunchInfo]
            compiler_runtimes[key] = support.compiler
            if getattr(support, "security", None):
                security_runtimes[key] = support.security
    toolsets, all_toolsets, contracts = {}, {}, {}
    for target, key in ctx.attr.toolsets.items():
        tools = target[EspIdfToolsetInfo]
        if key in contracts and contracts[key] != tools.contract:
            fail("SDK execution compilers have different machine/ABI/libc payload contracts")
        contracts[key] = tools.contract
        all_toolsets.setdefault(key, {})[tools.host] = tools
        if tools.host == ctx.attr.host:
            toolsets[key] = tools
    return [platform_common.ToolchainInfo(toolsets = toolsets, all_toolsets = all_toolsets, imports = ctx.attr.imports, python_metadata = ctx.attr.python_metadata, runtimes = runtimes, response_runtimes = response_runtimes, compiler_runtimes = compiler_runtimes, security_runtimes = security_runtimes, host = ctx.attr.host, path_separator = esp_idf_host_platform(ctx.attr.host).path_separator)]

esp_idf_execution_tools = rule(implementation = _esp_idf_execution_impl, attrs = {
    "host": attr.string(mandatory = True, doc = "ESP-IDF executable-host identifier, including ARM floating-point ABI."),
    "imports": attr.string_dict(),
    "python_metadata": attr.string_dict(),
    "toolsets": attr.label_keyed_string_dict(cfg = "exec", providers = [EspIdfToolsetInfo]),
    "runtimes": attr.label_keyed_string_dict(cfg = "exec", providers = [EspIdfRuntimeToolsInfo]),
})

def _esp_idf_cc_impl(ctx):
    return [platform_common.ToolchainInfo(
        cc_provider_in_toolchain = True,
        cc = ctx.attr.compiler[cc_common.CcToolchainInfo],
        esp_contract = json.decode(ctx.attr.contract),
    )]

esp_idf_compiler_binding = rule(implementation = _esp_idf_cc_impl, attrs = {
    "compiler": attr.label(mandatory = True, providers = [cc_common.CcToolchainInfo], doc = "Declared compiler executable matching the selected distribution contract."),
    "contract": attr.string(mandatory = True),
})
