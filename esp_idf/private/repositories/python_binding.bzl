"""Generic interpreter binding and provenance; no SDK policy or acquisition."""

load(":host_platforms.bzl", "esp_idf_check_host")

def _esp_idf_binding_impl(ctx):
    if bool(ctx.attr.python) != bool(ctx.attr.python_version):
        fail("Python binding requires python and python_version together")
    if len([value for value in [ctx.attr.base, ctx.attr.selection, ctx.attr.python] if value]) != 1:
        fail("Python binding requires exactly one explicit interpreter selection")
    if bool(ctx.attr.base) != bool(ctx.attr.execution_host):
        fail("Worker Python bindings require an execution_host and matching base")
    selected = json.decode(ctx.read(ctx.attr.base or ctx.attr.selection)) if ctx.attr.base or ctx.attr.selection else {}
    version = selected.get("python_version") or ctx.attr.python_version
    python = Label(selected["python"]) if selected else ctx.attr.python
    if not version or not python:
        fail("Python binding requires an explicit interpreter and python_version")
    if ctx.attr.base and (selected.get("schema") != 1 or selected.get("execution_only") or selected["release"] != str(ctx.attr.release)):
        fail("Worker base must be the matching SDK import Python binding")
    tooling = json.decode(ctx.read(ctx.attr._tools))
    if tooling.get("schema") != 1:
        fail("Unsupported reviewed Python tooling descriptor")
    host = tooling["host"]
    esp_idf_check_host(ctx, host)
    metadata = dict(
        schema = 1,
        host = ctx.attr.execution_host or host,
        resolution_host = host,
        execution_only = bool(ctx.attr.execution_host),
        runtime = ctx.attr.runtime,
        release = str(ctx.attr.release),
        python = str(python),
        python_version = version,
        index_url = selected.get("index_url", ctx.attr.index_url),
        lock = str(ctx.attr.lock),
        resolution = str(ctx.attr.resolution),
        environment = str(ctx.attr.environment) if not ctx.attr.execution_host else None,
    )
    ctx.file("python.json", json.encode_indent(metadata) + "\n", executable = False)
    ctx.file("BUILD.bazel", 'exports_files(["python.json"], visibility=["//visibility:public"])\n')
    return ctx.repo_metadata(reproducible = True)

esp_idf_python_binding_repository = repository_rule(implementation = _esp_idf_binding_impl, attrs = {
    "release": attr.label(mandatory = True),
    "base": attr.label(),
    "selection": attr.label(),
    "execution_host": attr.string(),
    "runtime": attr.string(mandatory = True),
    "index_url": attr.string(),
    "lock": attr.label(mandatory = True),
    "resolution": attr.label(mandatory = True),
    "environment": attr.label(mandatory = True),
    "_tools": attr.label(default = Label("@esp_python_tools//:resolver.json")),
    # Private repository API also supports tiny multi-interpreter test fixtures.
    "python": attr.label(),
    "python_version": attr.string(),
})
