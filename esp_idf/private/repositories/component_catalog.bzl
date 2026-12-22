"""Configuration-independent candidate acquisition and source-only catalog facades."""

load("@bazel_tools//tools/build_defs/repo:git.bzl", "new_git_repository")
load("@bazel_tools//tools/build_defs/repo:http.bzl", "http_archive")
load(":component_sources.bzl", "esp_idf_component_source")
load(":extension_metadata.bzl", "esp_idf_extension_metadata")
load(":host_platforms.bzl", "esp_idf_host_platform")
load(":sdk_metadata.bzl", "esp_idf_read_sdk")

def _esp_idf_catalog_run(ctx, runtime, operation, request):
    script = Label("//esp_idf/private/importer:component_repository.py")
    for name in ["component_repository.py", "component_discovery.py", "component_manifest.py", "host_tools.py"]:
        ctx.read(Label("//esp_idf/private/importer:" + name))
    environment = Label(runtime["environment"])
    ctx.read(environment)
    roots = json.decode(ctx.read(ctx.path(environment).dirname.get_child("paths.json")))
    metadata = json.decode(ctx.read(Label(runtime["metadata"])))
    if any([runtime[field] != metadata[field] for field in ["python", "lock", "release", "python_version"]]):
        fail("Component catalog Python snapshot provenance differs from its runtime")
    ctx.read(Label(runtime["lock"]))
    inputs = json.decode(ctx.read(Label(runtime["managed_inputs"])))
    release = json.decode(ctx.read(Label(runtime["release"])))
    expected = dict(schema = 1, release = runtime["release"], source = release["source"], python = runtime["python"], lock = runtime["lock"], roots = roots)
    if any([inputs.get(field) != value for field, value in expected.items()]) or not inputs.get("fingerprint"):
        fail("Component catalog SDK/runtime input fingerprint differs")
    guard = Label("//esp_idf/private/runtime:runtime.py")
    ctx.read(guard)
    work = "catalog-work"
    request = dict(request, home = str(ctx.path(work + "/home")))
    ctx.file(work + "/request.json", json.encode(request))
    bootstrap = "import runpy,sys; from pathlib import Path; from runtime import esp_idf_check_snapshot; esp_idf_check_snapshot(Path(sys.argv.pop(1)).read_text(), sys.argv.pop(1)); runpy.run_path(sys.argv.pop(1), run_name='__main__')"

    # Ten-minute repository SDK catalog invocation budget (not a BUILD timeout).
    result = ctx.execute([str(ctx.path(Label(runtime["python"]))), "-c", bootstrap, str(ctx.path(Label(runtime["lock"]))), runtime["python_version"], str(ctx.path(script)), operation, str(ctx.path(work + "/request.json"))], environment = {
        "PYTHONPATH": esp_idf_host_platform(metadata["resolution_host"]).path_separator.join([str(ctx.path(script).dirname), str(ctx.path(guard).dirname)] + [str(ctx.path(Label(root))) for root in roots]),
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }, timeout = 600)
    if result.return_code:
        fail("Component catalog " + operation + " failed:\n" + result.stdout + result.stderr)
    outputs = [line.removeprefix("ESP_IDF_MANAGED_RESULT=") for line in result.stdout.splitlines() if line.startswith("ESP_IDF_MANAGED_RESULT=")]
    if len(outputs) != 1:
        fail("Expected one component catalog result")
    return json.decode(outputs[0])

def _esp_idf_catalog_repository_impl(ctx):
    records = json.decode(ctx.attr.records)
    grouped = {}
    sources = []
    for key, entry in records.items():
        anchor = entry.pop("anchor")
        grouped.setdefault(str(anchor), []).append(dict(entry, key = key))
        source = anchor.rsplit(":", 1)[0] + ":sources"
        if source not in sources:
            sources.append(source)
    body = "load(" + repr(str(Label("//esp_idf/private/rules:catalogs.bzl"))) + ', "esp_idf_component_catalog")\n'
    body += "load(" + repr(str(Label("//esp_idf/private/rules:imports.bzl"))) + ", \"esp_idf_import_component\")\n"
    body += "load(" + repr(str(Label("//esp_idf/private/rules:sdk_sources.bzl"))) + ", \"esp_idf_dependency_group\")\n"
    body += "esp_idf_component_catalog(name = \"catalog\", records = " + repr({label: json.encode(items) for label, items in grouped.items()}) + ", roots = " + repr(ctx.attr.roots) + ", sources = " + repr(sources) + ", release = " + repr(ctx.attr.release) + ", runtime_key = " + repr(ctx.attr.runtime_key) + ", bindings = " + repr(ctx.attr.bindings) + ", environment = " + repr(ctx.attr.environment) + ", provided = " + repr(ctx.attr.provided) + ', visibility = ["//visibility:public"])\n'
    if len(ctx.attr.roots) != 1:
        fail("A component catalog requires exactly one root manifest")
    identities = sorted({identity: True for identity in ctx.attr.identities + [entry["identity"] for entries in grouped.values() for entry in entries]})
    component_body = "load(" + repr(str(Label("//esp_idf/private/rules:imports.bzl"))) + ', "esp_idf_import_component")\npackage(default_visibility=["//visibility:public"])\n'
    for identity in identities:
        component_body += "esp_idf_import_component(name=" + repr(identity) + ", identity=" + repr(identity) + ', catalog="//:catalog")\n'
    body += 'esp_idf_import_component(name="_all_components", all_components=True, catalog=":catalog")\n'
    body += 'esp_idf_dependency_group(name="components", deps=[":_all_components"], visibility=["//visibility:public"])\n'
    ctx.file("BUILD.bazel", body)
    ctx.file("components/BUILD.bazel", component_body)
    return ctx.repo_metadata(reproducible = True)

_esp_idf_catalog_repository = repository_rule(implementation = _esp_idf_catalog_repository_impl, attrs = {
    "identities": attr.string_list(),
    "records": attr.string(mandatory = True),
    "bindings": attr.string(mandatory = True),
    "release": attr.string(mandatory = True),
    "runtime_key": attr.string(mandatory = True),
    "roots": attr.string_dict(),
    "environment": attr.string_dict(),
    "provided": attr.string_dict(),
})

def _esp_idf_local_anchor(ctx, path, anchors):
    for anchor in anchors:
        suffix = "/".join([part for part in [anchor.package, anchor.name] if part])
        original = str(ctx.path(anchor))
        if not original.endswith("/" + suffix):
            continue
        root = original[:-len(suffix)].rstrip("/")
        if not path.startswith(root + "/"):
            continue
        parts = path[len(root) + 1:].split("/")
        for length in range(len(parts) - 1, -1, -1):
            package = "/".join(parts[:length])
            for filename in ["BUILD.bazel", "BUILD"]:
                build = ctx.path(root + ("/" + package if package else "") + "/" + filename)
                ctx.watch(build)
                if build.exists:
                    label = Label(str(anchor).split("//", 1)[0] + "//" + package + ":" + "/".join(parts[length:]))
                    ctx.read(label)
                    return label
    fail("Local dependency escapes declared source repositories: " + path)

def esp_idf_component_manager_impl(ctx):
    """Acquire source candidates without image configuration.

    Args:
        ctx: Module extension context with explicit source registrations.

    Returns:
        Non-reproducible extension metadata for mutable registry discovery.
    """
    shared, physical, validated, catalog_names = {}, {}, {}, {}
    for module in ctx.modules:
        for tag in module.tags.from_manifest:
            if tag.name in catalog_names or any([tag.name.startswith(prefix) for prefix in ["esp_component_", "esp_sources_"]]):
                fail("Duplicate or reserved component catalog repository name: " + tag.name)
            catalog_names[tag.name] = True
            for identity in tag.provided_dependencies:
                if len(identity.split("/")) not in [1, 2] or not all(identity.split("/")):
                    fail("Provided dependencies require component or namespace/component identities: " + identity)
            for key in tag.dependency_environment:
                normalized = key.upper()
                if normalized.startswith("PYTHON") or normalized in ["PATH", "HOME", "USERPROFILE", "IDF_PATH", "IDF_TARGET", "IDF_VERSION", "IDF_TOOLS_PATH", "IDF_BUILD_V2", "IDF_COMPONENT_CACHE_PATH", "IDF_COMPONENT_MANAGER", "IDF_COMPONENT_CHECK_NEW_VERSION", "IDF_SKIP_CHECK_SUBMODULES", "IDF_COMPONENT_CONSTRAINT_FILES", "XDG_CONFIG_HOME", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR"]:
                    fail("Reserved component environment variable: " + key)
            selected = esp_idf_read_sdk(ctx, tag.sdk)
            sdk_descriptor = selected.metadata
            release_label = selected.label
            release = sdk_descriptor
            runtime_label = Label(sdk_descriptor["runtime"])
            runtime = json.decode(ctx.read(runtime_label))
            if runtime["release"] != str(release_label):
                fail("Component catalog runtime must match its SDK release")
            sdk = ctx.path(Label(release["source"])).dirname
            builtins = sorted([p.basename for p in sdk.get_child("components").readdir() if p.is_dir and p.get_child("CMakeLists.txt").exists])
            manifests = []
            registered = {tag.manifest: "manifest_" + str(hash(str(tag.manifest))).replace("-", "n")}
            anchors = [tag.manifest]
            for label, name in registered.items():
                ctx.read(label)
                manifests.append(dict(path = str(ctx.path(label)), name = name, root = True, key = str(label)))
            provided, bindings = {}, {}
            records, visited, described, identities = {}, {}, {}, {}
            base = dict(sdk = str(sdk), version = release["version"], environment = tag.dependency_environment, builtins = builtins, download = tag.download_dependencies, provided = {identity: str(label) for identity, label in tag.provided_dependencies.items()})
            converged = False

            # Bound dynamic manifest expansion to 1024 rounds; fail explicitly
            # if it cannot converge, never publish an incomplete catalog.
            for _attempt in range(1024):
                result = _esp_idf_catalog_run(ctx, runtime, "catalog", dict(base, manifests = manifests))
                base["queries"] = result["queries"]
                identities.update({identity: True for identity in result.get("identities", [])})
                added = False
                for item in result["needed"].values():
                    identity = item["identity"]
                    original = tag.provided_dependencies[identity] if item["kind"] == "provided" else _esp_idf_local_anchor(ctx, item["path"], anchors)
                    key = identity + "@" + str(original)
                    if item["kind"] == "local":
                        bindings.setdefault(item["parent"], {})[item["locator"]] = key
                    if key in described:
                        continue
                    ctx.read(original)
                    info = _esp_idf_catalog_run(ctx, runtime, "describe", dict(base, manifests = [dict(path = str(ctx.path(original)), name = identity.replace("/", "__"))]))["manifests"][0]
                    view = esp_idf_component_source(original, shared, anchor = "idf_component.yml")
                    records[key] = dict(info, identity = identity, kind = item["kind"], source = "provided" if item["kind"] == "provided" else "local:" + str(original), anchor = view.label)
                    if item["kind"] == "provided":
                        provided[identity] = key
                    described[key] = True
                    manifests.append(dict(path = str(ctx.path(original)), name = identity.replace("/", "__"), root = False, key = key))
                    anchors.append(original)
                    added = True
                for key, record in result["candidates"].items():
                    if key in visited:
                        if "refs" in record:
                            records[key]["refs"] = sorted({ref: True for ref in records[key]["refs"] + record["refs"]})
                        continue
                    visited[key] = True
                    if record["kind"] == "archive":
                        destination = "catalog-archives/" + key + ".zip"
                        downloaded = ctx.download(record["url"], output = destination, canonical_id = record["component_hash"])
                        stage = "catalog-stage/" + downloaded.sha256
                        if downloaded.sha256 not in physical:
                            ctx.extract(destination, output = stage)
                            repository = "esp_component_" + downloaded.sha256
                            physical[downloaded.sha256] = dict(kind = "archive", repository = repository, urls = {}, sha256 = downloaded.sha256)
                        validation = downloaded.sha256 + ":" + record["component_hash"]
                        if validation not in validated:
                            _esp_idf_catalog_run(ctx, runtime, "validate", dict(base, path = str(ctx.path(stage)), component_hash = record["component_hash"]))
                            validated[validation] = True
                        physical[downloaded.sha256]["urls"][record["url"]] = True
                        repository = physical[downloaded.sha256]["repository"]
                        source = "@" + repository + "//:BUILD.bazel"
                        view = esp_idf_component_source(source, shared, anchor = "idf_component.yml")
                        path = str(ctx.path(stage)) + "/idf_component.yml"
                        record["archive_sha256"] = downloaded.sha256
                    else:
                        git_key = record["remote"] + "@" + record["commit"]
                        repository = "esp_component_git_" + str(hash(git_key)).replace("-", "n") + "_" + str(hash("git/" + git_key)).replace("-", "n")
                        stage = "catalog-git/" + key
                        _esp_idf_catalog_run(ctx, runtime, "git", dict(base, name = record["identity"], remote = record["remote"], commit = record["commit"], path = record["subdir"], component_hash = record["component_hash"], destination = str(ctx.path(stage))))
                        if repository not in physical:
                            physical[repository] = dict(kind = "git", repository = repository, remote = record["remote"], commit = record["commit"])
                        source = "@" + repository + "//:BUILD.bazel"
                        view = esp_idf_component_source(source, shared, subdir = record["subdir"] if record["subdir"] != "." else "", anchor = "idf_component.yml")
                        path = str(ctx.path(stage)) + "/idf_component.yml"
                    records[key] = dict(record, anchor = view.label)
                    manifests.append(dict(path = path, name = record["identity"].replace("/", "__"), root = False, key = key, dependencies = record["dependencies"]))
                    added = True
                if not added:
                    converged = True
                    break
            if not converged:
                fail("Component candidate graph exceeded 1024 acquisition rounds")
            _esp_idf_catalog_repository(name = tag.name, identities = sorted(identities), bindings = json.encode(bindings), release = str(release_label), runtime_key = str(runtime_label), records = json.encode(records), roots = {str(label): name for label, name in registered.items()}, provided = provided, environment = tag.dependency_environment)
    for item in physical.values():
        if item["kind"] == "archive":
            http_archive(name = item["repository"], urls = sorted(item["urls"]), sha256 = item["sha256"], canonical_id = item["sha256"], build_file_content = 'exports_files(["BUILD.bazel"])\n')
        else:
            new_git_repository(name = item["repository"], remote = item["remote"], commit = item["commit"], init_submodules = True, recursive_init_submodules = True, build_file_content = 'exports_files(["BUILD.bazel"])\n')
    return esp_idf_extension_metadata(ctx, reproducible = False, tags = "from_manifest")
