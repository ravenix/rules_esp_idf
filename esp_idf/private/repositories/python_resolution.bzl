"""Live SDK-constrained Python resolution; never reproducibly contents-cached."""

load(":host_platforms.bzl", "esp_idf_check_host", "esp_idf_host_platform")
load(":python_process.bzl", "ESP_IDF_PYTHON_PROCESS_ATTRS", "esp_idf_python_run")
load(":release_metadata.bzl", "esp_idf_read_release")

def _esp_idf_copy_requirements(ctx, source, sdk):
    # Preserve relative -r/-c semantics while normalizing checkout paths out of
    # the generated lock. Each transitive include is a tracked repository input.
    pending = [source]
    outputs = {str(source): "requirements.in"}

    # Module budget: bound transitive requirement reads to 256 distinct files.
    # Cycles are deduplicated; exceeding the budget fails instead of truncating.
    for index in range(256):
        if index >= len(pending):
            break
        path = pending[index]
        lines = []
        for line in ctx.read(path).splitlines():
            stripped = line.strip()
            include = None
            for option, flag in [("--requirement", "-r"), ("--constraint", "-c"), ("-r", "-r"), ("-c", "-c")]:
                if stripped.startswith(option):
                    include = (flag, stripped[len(option):].lstrip(" ="))
                    break
            if include:
                flag, relative = include
                if not relative or relative.startswith("/") or "://" in relative or " " in relative:
                    fail("Unsupported SDK requirement include: " + line)
                child = path.dirname.get_child(relative)
                if not str(child).startswith(str(sdk) + "/"):
                    fail("Requirement include leaves SDK: " + line)
                if str(child) not in outputs:
                    outputs[str(child)] = "requirement_" + str(len(pending)) + ".in"
                    pending.append(child)
                line = flag + " " + outputs[str(child)]
            lines.append(line)
        if index == 0:
            # Runtime snapshot/worker validation owns this dependency, even
            # when an older SDK does not happen to require it transitively.
            lines.extend(["packaging", "Jinja2>=3.0,<4"])
        ctx.file(outputs[str(path)], "\n".join(lines) + "\n", executable = False)
    if len(pending) > 256:
        fail("SDK requirement include graph exceeds 256 files")
    return outputs.values()

def _esp_idf_resolution_repository_impl(ctx):
    metadata = json.decode(ctx.read(ctx.attr.metadata))
    host = metadata["resolution_host"]
    python = Label(metadata["python"])
    python_version = metadata["python_version"]
    esp_idf_check_host(ctx, host)
    paths = {}
    release = esp_idf_read_release(ctx, ctx.attr.release)
    for name, label in [("python", python), ("requirements", Label(release["requirements"])), ("constraints", Label(release["constraints"]))]:
        paths[name] = ctx.path(label)
        ctx.watch(paths[name])

    bootstrap = json.decode(ctx.read(ctx.attr._tools))
    backend = ctx.path(Label(bootstrap["backend"]))
    ctx.watch_tree(backend)
    resolver = ctx.attr.resolver
    if not resolver:
        if not bootstrap.get("resolver_supported", True):
            fail("No reviewed uv wheel for this host; supply an explicit rules_python-provisioned resolver")
        if bootstrap.get("schema") != 1:
            fail("Unsupported ESP-IDF Python resolver descriptor")
        esp_idf_check_host(ctx, bootstrap["host"])
        resolver = Label(bootstrap["executable"])
    paths["resolver"] = ctx.path(resolver)
    ctx.watch(paths["resolver"])

    version = ctx.execute([str(paths["python"]), "-I", "-B", "-c", "import sys; print(str(sys.version_info.major) + '.' + str(sys.version_info.minor))"], environment = {"PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    if version.return_code or version.stdout.strip() != python_version:
        fail("Python interpreter differs from declared python_version")
    sdk = ctx.path(Label(release["source"])).dirname
    checker = sdk.get_child("tools", "python_version_checker.py")
    ctx.watch(checker)
    checked = ctx.execute([str(paths["python"]), "-I", "-B", str(checker)], environment = {"PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    if checked.return_code:
        fail("Python is incompatible with SDK: " + checked.stdout + checked.stderr)

    # Copy inputs to fixed relative names: no checkout/host paths enter the lock.
    requirement_inputs = _esp_idf_copy_requirements(ctx, paths["requirements"], sdk)
    ctx.file("constraints.txt", ctx.read(paths["constraints"]))
    ctx.file("home/.keep", "")

    ctx.report_progress("Resolving hash-locked ESP-IDF Python tools")
    platform_args = []
    if ctx.attr.execution_host:
        if not ctx.attr.base:
            fail("Worker resolution requires the matching import Python binding")
        base = json.decode(ctx.read(ctx.attr.base))
        if base.get("schema") != 1 or base.get("execution_only"):
            fail("Worker base must be an import Python binding")
        if base["release"] != str(ctx.attr.release):
            fail("Worker base belongs to a different SDK release")

        # A worker can be loaded concurrently with its base. Refresh the base's
        # live repository before reading its stable lock, even with warm caches.
        if base.get("resolution"):
            ctx.read(Label(base["resolution"]))
        base_lock = Label(base["lock"])
        platform_args = ["--constraint", str(ctx.path(base_lock))]
        if ctx.attr.execution_host != host:
            target = esp_idf_host_platform(ctx.attr.execution_host)
            if not target.python_platform:
                fail("uv has no cross-resolution platform for " + target.name + "; provide a platform-specific lock/runtime explicitly")
            platform_args += ["--python-platform", target.python_platform]
    esp_idf_python_run(ctx, metadata, [
        "--no-config",
        "--no-cache",
        "--no-progress",
        "--no-python-downloads",
        "pip",
        "compile",
        "requirements.in",
        "--constraint",
        "constraints.txt",
        "--python",
        str(paths["python"]),
        "--upgrade",
        "--generate-hashes",
        "--no-header",
        "--no-annotate",
        "--no-emit-index-url",
        "--no-build-isolation",
        "--output-file",
        "requirements_lock.txt",
    ] + (["--default-index", metadata["index_url"]] if metadata["index_url"] else []) + platform_args, [backend], executable = paths["resolver"], failure_message = "ESP-IDF Python resolution failed")
    ctx.file("BUILD.bazel", 'exports_files(["requirements_lock.txt"], visibility = ["//visibility:public"])\n')
    for temporary in list(requirement_inputs) + ["constraints.txt", "home"]:
        ctx.delete(temporary)

    # A live package index is deliberately a moving input. Never put this repo
    # into the reproducible repository-contents cache.
    return ctx.repo_metadata(reproducible = False)

esp_idf_python_resolution_repository = repository_rule(
    implementation = _esp_idf_resolution_repository_impl,
    local = True,
    attrs = dict(ESP_IDF_PYTHON_PROCESS_ATTRS, **{
        "release": attr.label(mandatory = True, allow_single_file = True, doc = "Selected SDK release descriptor label."),
        "metadata": attr.label(mandatory = True, allow_single_file = True),
        "execution_host": attr.string(),
        "base": attr.label(allow_single_file = True),
        "resolver": attr.label(allow_single_file = True),
    }),
)
