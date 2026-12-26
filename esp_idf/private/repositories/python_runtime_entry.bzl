"""Demand-time live barrier in front of a stable SDK runtime installation."""

def _esp_idf_entry_impl(ctx):
    # Repository marker validation can reuse transitive directory watches without
    # visiting a local resolver. This small local entry makes freshness explicit
    # even for a query of the runtime descriptor, before the stable repo is read.
    ctx.read(ctx.attr.resolution)
    files = ["runtime.json", "requirements_lock.txt", "environment", "paths.json", "requirements.bzl", "python.json"]
    for name in files:
        ctx.symlink(ctx.path(ctx.attr.runtime.same_package_label(name)), name)
    body = 'package(default_visibility=["//visibility:public"])\nexports_files(' + repr(files) + ")\n"
    for name in ["tools", "action_tools", "flash", "flash_driver"] + ([] if ctx.attr.execution_only else ["flash_runtime", "encryption_runtime", "provision_runtime"]):
        body += "alias(name=" + repr(name) + ", actual=" + repr(str(ctx.attr.runtime.same_package_label(name))) + ")\n"
    ctx.file("BUILD.bazel", body)
    return ctx.repo_metadata(reproducible = False)

esp_idf_python_runtime_entry_repository = repository_rule(implementation = _esp_idf_entry_impl, local = True, attrs = {
    "resolution": attr.label(mandatory = True),
    "runtime": attr.label(mandatory = True),
    "execution_only": attr.bool(),
})
