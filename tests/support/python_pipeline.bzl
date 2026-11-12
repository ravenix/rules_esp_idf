"""Private declarations for isolated Python repository contract tests."""

# Private fixtures exercise the production Python repository pipeline.
# buildifier: disable=bzl-visibility
load("//esp_idf/private/repositories:python_bindings.bzl", "esp_idf_declare_python")

def _esp_idf_impl(ctx):
    for module in ctx.modules:
        for tag in module.tags.runtime:
            esp_idf_declare_python(name = tag.name, release = tag.release, python = tag.python, python_version = tag.python_version, resolver = tag.resolver, index_url = tag.index_url, execution_host = tag.execution_host, base = tag.base)
    return ctx.extension_metadata(reproducible = True)

esp_idf_test_python = module_extension(implementation = _esp_idf_impl, tag_classes = {"runtime": tag_class(attrs = {
    "name": attr.string(mandatory = True),
    "release": attr.label(mandatory = True),
    "python": attr.label(),
    "python_version": attr.string(),
    "resolver": attr.label(),
    "index_url": attr.string(),
    "execution_host": attr.string(),
    "base": attr.label(),
})})
