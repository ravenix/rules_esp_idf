"""Declaration-only execution toolchain registration, independent of SDK facades."""

load(":host_platforms.bzl", "esp_idf_host_platform")

def _esp_idf_runtime_registration_impl(ctx):
    registry = json.decode(ctx.read(ctx.attr.registry))
    body = 'package(default_visibility=["//visibility:public"])\n'
    for host, target in sorted(registry.items()):
        body += "toolchain(name=" + repr("execution_" + host.replace("-", "_")) + ", toolchain=" + repr(target) + ", toolchain_type=" + repr(str(Label("//esp_idf/toolchains:execution_type"))) + ", exec_compatible_with=" + repr(esp_idf_host_platform(host).constraints) + ")\n"
    ctx.file("BUILD.bazel", body)
    return ctx.repo_metadata(reproducible = True)

esp_idf_runtime_registration = repository_rule(implementation = _esp_idf_runtime_registration_impl, attrs = {"registry": attr.label(mandatory = True, allow_single_file = True)})
