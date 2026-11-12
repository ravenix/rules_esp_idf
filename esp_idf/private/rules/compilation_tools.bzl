"""Private opt-in for module-owned response-plan and launch protocols."""

load("//esp_idf/toolchains:python_tool.bzl", "EspIdfPythonActionInfo")

EspIdfResponseLaunchInfo = provider("Module-owned planning and launch support for response Files.", fields = [])

def _esp_idf_impl(ctx):
    tool = ctx.attr.tool
    return [tool[DefaultInfo], tool[EspIdfPythonActionInfo], EspIdfResponseLaunchInfo()]

esp_idf_compilation_tool = rule(
    implementation = _esp_idf_impl,
    attrs = {"tool": attr.label(mandatory = True, providers = [EspIdfPythonActionInfo])},
)
