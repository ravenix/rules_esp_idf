"""SDK/runtime tree watches kept outside the module-extension lockfile."""

load(":python_inputs.bzl", "esp_idf_python_interpreter_root")

def _esp_idf_managed_inputs_impl(ctx):
    metadata = json.decode(ctx.read(ctx.attr.metadata))
    release = json.decode(ctx.read(Label(metadata["release"])))
    source = Label(release["source"])
    python_label = ctx.attr.python or Label(metadata["python"])
    python = ctx.path(python_label)
    if metadata["python"] != str(python_label):
        fail("Managed input fingerprint interpreter differs from its SDK snapshot")
    trees = [(str(source), str(ctx.path(source).dirname), False)]
    trees += [(str(root), str(ctx.path(root)), True) for root in ctx.attr.roots]
    trees.append((str(python_label), str(esp_idf_python_interpreter_root(python)), True))
    for _, path, _ in trees:
        ctx.watch_tree(path)
    ctx.watch(ctx.attr._fingerprinter)
    identity = dict(
        schema = 1,
        release = metadata["release"],
        source = str(source),
        python = str(python_label),
        lock = metadata["lock"],
        roots = [str(root) for root in ctx.attr.roots],
    )
    ctx.file("request.json", json.encode(dict(identity = identity, trees = trees)), executable = False)

    # Ten-minute repository fingerprinter timeout; changes affect scheduling,
    # not the canonical inventory bytes or productive action selection.
    result = ctx.execute([str(python), "-I", "-B", str(ctx.path(ctx.attr._fingerprinter)), str(ctx.path("request.json")), str(ctx.path("inputs.json"))], timeout = 600)
    if result.return_code:
        fail("Managed resolution input fingerprint failed:\n" + result.stdout + result.stderr)
    ctx.delete("request.json")
    ctx.file("BUILD.bazel", 'exports_files(["inputs.json"], visibility=["//visibility:public"])\n')
    return ctx.repo_metadata(reproducible = True)

esp_idf_managed_inputs_repository = repository_rule(implementation = _esp_idf_managed_inputs_impl, attrs = {
    "metadata": attr.label(mandatory = True, allow_single_file = True),
    "python": attr.label(allow_single_file = True),
    "roots": attr.label_list(mandatory = True),
    "_fingerprinter": attr.label(default = Label("//esp_idf/private/importer:managed_inputs.py"), allow_single_file = True),
})
