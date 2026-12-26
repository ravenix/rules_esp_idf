"""Private opt-in for module-owned response-plan and launch protocols."""

load("//esp_idf/toolchains:python_tool.bzl", "EspIdfPythonActionInfo")

EspIdfResponseLaunchInfo = provider("Module-owned planning and launch support for response Files.", fields = ["compiler", "security"])

def _esp_idf_impl(ctx):
    tool = ctx.attr.tool
    compiler = ctx.attr.compiler[EspIdfPythonActionInfo] if ctx.attr.compiler else tool[EspIdfPythonActionInfo]
    original = tool[EspIdfPythonActionInfo]
    if compiler.host != original.host or compiler.release != original.release or compiler.lock != original.lock:
        fail("Compiler runtime must use the same SDK, worker and snapshot as the generator")
    security = ctx.attr.security[EspIdfPythonActionInfo] if getattr(ctx.attr, "security", None) else None
    if security and (security.host != original.host or security.release != original.release or security.lock != original.lock):
        fail("Security runtime must use the same SDK, worker and snapshot as the generator")
    return [tool[DefaultInfo], original, EspIdfResponseLaunchInfo(compiler = compiler, security = security)]

esp_idf_compilation_tool = rule(
    implementation = _esp_idf_impl,
    attrs = {
        "tool": attr.label(mandatory = True, providers = [EspIdfPythonActionInfo]),
        "compiler": attr.label(providers = [EspIdfPythonActionInfo]),
        "security": attr.label(providers = [EspIdfPythonActionInfo]),
    },
)
