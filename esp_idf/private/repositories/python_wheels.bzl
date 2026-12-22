"""Cacheable artifact selection and binary installation, independent of builders."""

load(":host_platforms.bzl", "esp_idf_host_platform")
load(":python_process.bzl", "ESP_IDF_PYTHON_PROCESS_ATTRS", "esp_idf_python_platform_args", "esp_idf_python_run", "esp_idf_python_tools")

def _esp_idf_plan_impl(ctx):
    lock = ctx.read(ctx.attr.lock)
    metadata = json.decode(ctx.read(ctx.attr.metadata))
    if ctx.attr.source or ctx.attr.build_backend:
        # Source metadata and its build backend execute on the import host.
        # Worker source wheels are checked for platform independence at install.
        metadata = dict(metadata, host = metadata["resolution_host"], execution_only = False)
    artifacts = []
    if lock.strip():
        tools = esp_idf_python_tools(ctx, ["pip"])
        paths = [tools["pip"]]
        if ctx.attr.source:
            backend = ctx.path(ctx.attr.backend)
            ctx.watch_tree(backend)
            paths.append(backend)
        ctx.file("requirements.txt", lock)
        esp_idf_python_run(ctx, metadata, ["-m", "pip", "--isolated", "install", "--dry-run", "--ignore-installed", "--no-deps", "--no-cache-dir", "--no-build-isolation", "--require-hashes", "--report=report.json", "--no-binary=:all:" if ctx.attr.source else "--only-binary=:all:", "-r", "requirements.txt"] + (["--index-url=" + metadata["index_url"]] if metadata["index_url"] else []) + esp_idf_python_platform_args(ctx, metadata), paths)
        for item in json.decode(ctx.read("report.json"))["install"]:
            download = item["download_info"]
            digest = download["archive_info"].get("hashes", {}).get("sha256")
            if not digest:
                fail("Python artifact requires SHA-256: " + download["url"])
            filename = download["url"].split("?", 1)[0].rsplit("/", 1)[-1]
            if not filename or ":" in filename or "\\" in filename or filename in [".", ".."]:
                fail("Invalid Python artifact filename")
            if not ctx.attr.source and not filename.endswith(".whl"):
                fail("A binary Python dependency requires a compatible wheel")
            artifacts.append(dict(name = item["metadata"]["name"], version = item["metadata"]["version"], url = download["url"], sha256 = digest, filename = filename))
        ctx.delete("requirements.txt")
        ctx.delete("report.json")
    ctx.file("artifacts.json", json.encode_indent(dict(schema = 1, artifacts = sorted(artifacts, key = _esp_idf_artifact_name))) + "\n", executable = False)
    ctx.file("BUILD.bazel", 'exports_files(["artifacts.json"], visibility=["//visibility:public"])\n')
    return ctx.repo_metadata(reproducible = True)

def _esp_idf_artifact_name(item):
    return item["name"]

def esp_idf_download_python_artifacts(ctx):
    """Download only hash-bound selected artifacts through Bazel's download cache.

    Args:
        ctx: Repository context with an explicit artifact plan.

    Returns:
        Downloaded artifact paths."""
    plan = json.decode(ctx.read(ctx.attr.plan))
    if plan.get("schema") != 1:
        fail("Unsupported Python artifact manifest")
    paths = []
    for item in plan["artifacts"]:
        path = "artifacts/" + item["filename"]
        ctx.download(url = item["url"], sha256 = item["sha256"], output = path)
        paths.append(str(ctx.path(path)))
    return paths

def esp_idf_install_python_wheels(ctx, metadata, wheels, pure_only = False):
    """Install foreign or local wheels without executing their Python modules.

    Args:
        ctx: Repository context.
        metadata: Explicit interpreter and dependency-platform descriptor.
        wheels: Already downloaded or built wheel paths.
        pure_only: Reject source-built wheels with native or platform-bound data.

    Returns:
        Reproducible repository metadata."""
    ctx.file("site-packages/.empty", "", executable = False)
    if wheels:
        tools = esp_idf_python_tools(ctx, ["installer"])
        ctx.watch(ctx.attr._installer)
        kind = esp_idf_host_platform(metadata["host"]).script_kind
        ctx.file("install.json", json.encode(dict(root = str(ctx.path(".")), script_kind = kind, wheels = wheels, pure_only = pure_only)))
        esp_idf_python_run(ctx, metadata, [str(ctx.path(ctx.attr._installer)), str(ctx.path("install.json"))], [tools["installer"]])
        ctx.delete("install.json")
    ctx.delete("artifacts")
    files = json.decode(ctx.read("inventory.json")) if wheels else ["site-packages/.empty"]
    sources = [path for path in files if path.endswith(".py")]
    data = [path for path in files if not path.endswith(".py")]
    ctx.file("BUILD.bazel", 'load("@rules_python//python:defs.bzl", "py_library")\npackage(default_visibility=["//visibility:public"])\npy_library(name="pkg", srcs=' + repr(sources) + ", data=" + repr(data) + ', imports=["site-packages"])\nexports_files(["site-packages"])\n')
    ctx.delete("inventory.json")
    return ctx.repo_metadata(reproducible = True)

def _esp_idf_binary_impl(ctx):
    metadata = json.decode(ctx.read(ctx.attr.metadata))
    return esp_idf_install_python_wheels(ctx, metadata, esp_idf_download_python_artifacts(ctx), pure_only = ctx.attr.pure_only)

# Origin: python_process.bzl process attrs and python_install.py.
# Rationale: Common artifact/install inputs; selected wheels stay explicit repository attrs.
ESP_IDF_PYTHON_REPOSITORY_TOOLS = dict(
    ESP_IDF_PYTHON_PROCESS_ATTRS,
    metadata = attr.label(mandatory = True),
    _installer = attr.label(default = Label(":python_install.py")),
)

esp_idf_python_artifact_plan = repository_rule(implementation = _esp_idf_plan_impl, attrs = dict(ESP_IDF_PYTHON_REPOSITORY_TOOLS, lock = attr.label(mandatory = True), source = attr.bool(), build_backend = attr.bool(), backend = attr.label()))
esp_idf_python_binary_repository = repository_rule(implementation = _esp_idf_binary_impl, attrs = dict(ESP_IDF_PYTHON_REPOSITORY_TOOLS, plan = attr.label(mandatory = True), pure_only = attr.bool()))
