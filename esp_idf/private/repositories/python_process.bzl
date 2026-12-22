"""One isolated repository process boundary with complete interpreter/tool inputs."""

load(":host_platforms.bzl", "esp_idf_check_host", "esp_idf_host_platform")
load(":python_inputs.bzl", "esp_idf_python_interpreter_root")

def esp_idf_python_run(ctx, metadata, arguments, paths, executable = None, failure_message = "SDK Python provisioning failed"):
    """Run an explicit Python module or executable with a clean SDK environment.

    Args:
        ctx: Repository context.
        metadata: Explicit interpreter and resolution host descriptor.
        arguments: Arguments passed to the selected executable.
        paths: Complete repository-owned import directories.
        executable: Optional explicit executable; otherwise the selected Python.
        failure_message: Operation-specific diagnostic for a failed process.

    Returns:
        Successful process result."""
    host = esp_idf_check_host(ctx, metadata["resolution_host"])
    python = ctx.path(Label(metadata["python"]))
    ctx.watch_tree(esp_idf_python_interpreter_root(python))
    ctx.watch(ctx.attr._host_tools)
    if executable:
        ctx.watch(executable)
    for path in paths:
        ctx.watch_tree(path)
    ctx.file("home/.keep", "", executable = False)
    deployment = ["--macos-deployment-target=11.0"] if metadata.get("execution_only") and esp_idf_host_platform(metadata["host"]).os == "osx" else []

    # Provisioning timeout: 20 minutes, including source-wheel metadata work.
    # This operator budget is not serialized into worker compiler identities.
    result = ctx.execute([
        str(python),
        "-I",
        "-B",
        str(ctx.path(ctx.attr._host_tools)),
        str(ctx.path("home")),
        "--python-path=" + host.path_separator.join([str(path) for path in paths]),
    ] + deployment + [str(executable or python)] + arguments, timeout = 1200, quiet = True)
    ctx.delete("home")
    if result.return_code:
        fail(failure_message + ":\n" + result.stdout + result.stderr)
    return result

def esp_idf_python_tools(ctx, names):
    """Resolve and completely track module-owned repository tools.

    Args:
        ctx: Repository context.
        names: Required descriptor keys.

    Returns:
        Tracked paths indexed by tool name."""
    tools = json.decode(ctx.read(ctx.attr._tools))
    if tools.get("schema") != 1:
        fail("Unsupported ESP-IDF Python tooling descriptor")
    result = {}
    for name in names:
        result[name] = ctx.path(Label(tools[name]))
        ctx.watch_tree(result[name])
    return result

def esp_idf_python_check_interpreter(ctx, metadata):
    """Check the actual configured interpreter through the isolated boundary.

    Args:
        ctx: Repository context with isolated process attributes.
        metadata: Explicit interpreter, version and resolution-host binding.
    """
    query = "import sys; print(str(sys.version_info.major) + '.' + str(sys.version_info.minor))"
    result = esp_idf_python_run(ctx, metadata, ["-I", "-B", "-c", query], [])
    if result.stdout.strip() != metadata["python_version"]:
        fail("Python interpreter differs from declared python_version")

# Origin: python_process.bzl esp_idf_python_run and reviewed resolver descriptor.
# Rationale: Share complete provisioning-tool attrs without adding SDK selection to extraction.
ESP_IDF_PYTHON_PROCESS_ATTRS = {
    "_tools": attr.label(default = Label("@esp_python_tools//:resolver.json")),
    "_host_tools": attr.label(default = Label("//esp_idf/private/importer:host_tools.py")),
}

def esp_idf_python_platform_args(ctx, metadata):
    """Adapt a declared execution platform to pip's cross-wheel arguments.

    Args:
        ctx: Repository context.
        metadata: Explicit SDK interpreter and execution-host descriptor.

    Returns:
        Compatible platform/Python/ABI arguments, or no overrides for local imports.
    """
    if not metadata["execution_only"]:
        return []
    host = esp_idf_host_platform(metadata["host"])
    platforms = host.wheel_platforms
    if host.os == "osx":
        tools = esp_idf_python_tools(ctx, ["packaging"])
        arch = "arm64" if host.cpu == "aarch64" else host.cpu
        query = "import json,sys; from packaging.tags import mac_platforms; print(json.dumps(list(mac_platforms(version=(11,0), arch=sys.argv[1]))))"
        result = esp_idf_python_run(ctx, metadata, ["-c", query, arch], [tools["packaging"]])
        platforms = json.decode(result.stdout)
    if not platforms:
        fail("No cross-wheel platform adapter for " + host.name)
    return ["--python-version=" + metadata["python_version"], "--implementation=cp", "--abi=cp" + metadata["python_version"].replace(".", ""), "--abi=abi3", "--abi=none"] + ["--platform=" + platform for platform in platforms]
