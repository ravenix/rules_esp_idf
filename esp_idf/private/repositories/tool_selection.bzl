"""Resolve toolset requests without materializing compiler distributions."""

load("//esp_idf/private/repositories:host_platforms.bzl", "esp_idf_current_host")
load("//esp_idf/private/repositories:release_metadata.bzl", "esp_idf_read_release")
load("//esp_idf/private/repositories:targets.bzl", "esp_idf_read_target")
load("//esp_idf/private/repositories:tools_manifest.bzl", "esp_idf_resolve_tools")

def esp_idf_select_toolset(ctx, release, chip, host = "", versions = {}, compiler_only = False):
    """Resolve a versioned request without materializing distributions.

    Args:
        ctx: Bazel rule, repository or module-extension context.
        release: Release used by this declaration.
        chip: Chip used by this declaration.
        host: Host used by this declaration.
        versions: Versions used by this declaration.
        compiler_only: Compiler only used by this declaration.

    Returns:
        The selected value or declared provider contract.
    """
    host = esp_idf_current_host(ctx, host).name
    descriptor = esp_idf_read_release(ctx, release)
    target = esp_idf_read_target(ctx, Label(descriptor["source"]), chip)
    manifest = Label(descriptor["manifest"])
    content = ctx.read(manifest)
    resolved = esp_idf_resolve_tools(json.decode(content), chip, host, versions, target.compiler, compiler_only)
    if resolved.error:
        fail(str(manifest) + ": " + resolved.error)
    compiler_version = resolved.tools[target.compiler]["version"]
    compiler_record = [tool for tool in json.decode(content)["tools"] if tool["name"] == target.compiler][0]
    version_record = [version for version in compiler_record["versions"] if version["name"] == compiler_version][0]

    # Reviewed archive provenance is independent of target compatibility.
    family = dict(
        compiler = target.compiler,
        version = compiler_version,
        triple = target.triple,
    )
    inventory = {key: value["sha256"] for key, value in sorted(version_record.items()) if type(value) == "dict" and "sha256" in value}
    return dict(compiler_family = family, compiler_inventory = inventory, schema = 2, kind = "esp_idf_toolset_request", manifest = str(manifest), manifest_content = content, tools = resolved.tools, chip = chip, host = host, compiler = target.compiler, triple = target.triple, cpu = target.cpu, abi = target.abi)

def _esp_idf_request_impl(ctx):
    ctx.file("toolset.json", ctx.attr.request + "\n")
    ctx.file("BUILD.bazel", 'exports_files(["toolset.json"], visibility=["//visibility:private"])\nfilegroup(name="request", srcs=["toolset.json"], visibility=["//visibility:public"])\n')
    return ctx.repo_metadata(reproducible = True)

esp_idf_toolset_request = repository_rule(implementation = _esp_idf_request_impl, attrs = {"request": attr.string(mandatory = True)})
