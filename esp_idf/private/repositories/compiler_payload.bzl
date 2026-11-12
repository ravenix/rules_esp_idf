"""Inspect target semantics independently of archive extraction and SDK models."""

load(":python_process.bzl", "ESP_IDF_PYTHON_PROCESS_ATTRS", "esp_idf_python_check_interpreter", "esp_idf_python_run", "esp_idf_python_tools")

def _esp_idf_impl(ctx):
    anchor = ctx.path(ctx.attr.metadata)
    metadata = json.decode(ctx.read(anchor))
    ctx.watch_tree(anchor.dirname)
    ctx.watch(ctx.attr.inspector)
    bootstrap = json.decode(ctx.read(ctx.attr._tools))
    parser = esp_idf_python_tools(ctx, ["elf_parser"])["elf_parser"]
    esp_idf_python_check_interpreter(ctx, bootstrap)
    result = esp_idf_python_run(ctx, bootstrap, [str(ctx.path(ctx.attr.inspector)), str(anchor.dirname.get_child(metadata["distribution"])), metadata["sysroot_triple"], metadata["gcc_version"]], [parser])
    metadata.update(json.decode(result.stdout))
    ctx.file("payload.json", json.encode(metadata) + "\n")
    ctx.file("BUILD.bazel", 'exports_files(["payload.json"], visibility=["//visibility:public"])\n')
    return ctx.repo_metadata(reproducible = True)

esp_idf_compiler_payload_repository = repository_rule(implementation = _esp_idf_impl, attrs = dict(ESP_IDF_PYTHON_PROCESS_ATTRS, **{
    "metadata": attr.label(mandatory = True, allow_single_file = True, doc = "Complete source/tool/Python provenance descriptor."),
    "inspector": attr.label(default = Label("//esp_idf/private/importer:compiler_contract.py"), allow_single_file = True),
}))
