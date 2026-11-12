"""SDK-locked source wheels, isolated from immutable binary installations."""

load(":python_process.bzl", "esp_idf_python_run", "esp_idf_python_tools")
load(":python_wheels.bzl", "ESP_IDF_PYTHON_REPOSITORY_TOOLS", "esp_idf_download_python_artifacts", "esp_idf_install_python_wheels")

def _esp_idf_source_impl(ctx):
    metadata = json.decode(ctx.read(ctx.attr.metadata))
    artifacts = esp_idf_download_python_artifacts(ctx)
    wheels = []
    if artifacts:
        backend = ctx.path(ctx.attr.backend)
        ctx.watch_tree(backend)
        tools = esp_idf_python_tools(ctx, ["pip"])
        build_metadata = dict(metadata, host = metadata["resolution_host"], execution_only = False)
        esp_idf_python_run(ctx, build_metadata, ["-m", "pip", "--isolated", "wheel", "--no-deps", "--no-cache-dir", "--no-build-isolation", "--no-index", "--wheel-dir=built"] + artifacts, [tools["pip"], backend])
        wheels = [str(path) for path in ctx.path("built").readdir() if path.basename.endswith(".whl")]
        if len(wheels) != len(artifacts):
            fail("Source build did not produce exactly one wheel per pinned package")
    result = esp_idf_install_python_wheels(ctx, metadata, wheels, pure_only = metadata["execution_only"])
    ctx.delete("built")
    return result

esp_idf_python_source_repository = repository_rule(implementation = _esp_idf_source_impl, attrs = dict(ESP_IDF_PYTHON_REPOSITORY_TOOLS, plan = attr.label(mandatory = True), backend = attr.label(mandatory = True)))
