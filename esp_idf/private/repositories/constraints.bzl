"""Moving and explicit constraints, outside immutable SDK extraction loads."""

def _esp_idf_constraints_impl(ctx):
    # Preserve the public constraints label for consumer-provided files.
    source = ctx.path(ctx.attr.source)
    if not source.exists or source.is_dir:
        fail("Constraints label must point to an existing file")
    ctx.file("file/constraints.txt", ctx.read(source), executable = False)
    ctx.file("file/BUILD.bazel", 'exports_files(["constraints.txt"], visibility = ["//visibility:public"])\n')

esp_idf_constraints_repository = repository_rule(
    implementation = _esp_idf_constraints_impl,
    attrs = {"source": attr.label(mandatory = True, allow_single_file = True, doc = "Explicit source or descriptor input label.")},
)

def _esp_idf_live_constraints_impl(ctx):
    # Upstream mutates these URLs. Never freeze them in a reproducible repository
    # or accept a stale download-cache entry in place of a live refresh.
    downloaded = ctx.download(url = ctx.attr.url, output = "file/constraints.txt")
    if not ctx.read("file/constraints.txt").strip():
        fail("ESP-IDF constraints download is empty: " + ctx.attr.url)
    ctx.file("provenance.json", json.encode(dict(url = ctx.attr.url, sha256 = downloaded.sha256)) + "\n", executable = False)
    ctx.file("file/BUILD.bazel", 'exports_files(["constraints.txt"], visibility=["//visibility:public"])\n')
    ctx.file("BUILD.bazel", 'exports_files(["provenance.json"], visibility=["//visibility:public"])\n')
    return ctx.repo_metadata(reproducible = False)

esp_idf_live_constraints_repository = repository_rule(implementation = _esp_idf_live_constraints_impl, local = True, attrs = {
    "url": attr.string(mandatory = True),
})
