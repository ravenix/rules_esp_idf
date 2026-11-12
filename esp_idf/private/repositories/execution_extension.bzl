"""SDK-specific executable capabilities selected through Bazel execution toolchains."""

load("//esp_idf/private/repositories:execution_repositories.bzl", "esp_idf_execution_registry")
load("//esp_idf/private/repositories:host_platforms.bzl", "esp_idf_current_host")
load("//esp_idf/private/repositories:python_bindings.bzl", "esp_idf_declare_python")
load("//esp_idf/private/repositories:sdk_metadata.bzl", "esp_idf_read_sdk")
load("//esp_idf/private/repositories:shared_tools.bzl", "esp_idf_bind_toolset", "esp_idf_declare_shared")
load("//esp_idf/private/repositories:tool_selection.bzl", "esp_idf_select_toolset")
load(":execution_registration.bzl", "esp_idf_runtime_registration")
load(":sdk_declaration_schema.bzl", "esp_idf_sdk_declarations_decode")

def _esp_idf_execution_extension_impl(ctx):
    declarations = esp_idf_sdk_declarations_decode(ctx.read(Label("@esp_idf_sdks//:sdks.json")))
    bindings = {}
    local = json.decode(ctx.read(Label("@esp_python_tools//:resolver.json")))["host"] if any([entry["hosts"] for entry in declarations["sdks"]]) else None
    for entry in declarations["sdks"]:
        for configured in entry["hosts"]:
            host = local if configured == "local" else esp_idf_current_host(ctx, configured).name
            key = (entry["sdk"], host)
            if key in bindings:
                fail("Duplicate SDK execution host: " + str(key))
            bindings[key] = Label(entry["sdk"])
    shared, entries = {}, []
    for (descriptor, host), label in bindings.items():
        selected = esp_idf_read_sdk(ctx, label)
        sdk = selected.metadata
        imported = sdk["runtime"]
        metadata = sdk["python_metadata"]
        selected_runtime = imported
        if host != local:
            worker = esp_idf_declare_python("esp_worker_" + str(hash(descriptor + host)).replace("-", "n"), selected.label, execution_host = host, base = Label(metadata))
            selected_runtime = worker.runtime
        release_label = selected.label
        release = sdk
        root = ctx.path(Label(release["source"])).dirname
        chips = sorted([path.basename[len("toolchain-"):-len(".cmake")] for path in root.get_child("tools", "cmake").readdir() if path.basename.startswith("toolchain-") and path.basename.endswith(".cmake") and root.get_child("components", "soc", path.basename[len("toolchain-"):-len(".cmake")]).exists])
        chips = [chip for chip in chips if "set(_CMAKE_TOOLCHAIN_PREFIX " in ctx.read(root.get_child("tools", "cmake", "toolchain-" + chip + ".cmake")) or "set(CMAKE_C_COMPILER " in ctx.read(root.get_child("tools", "cmake", "toolchain-" + chip + ".cmake"))]
        manifest = json.decode(ctx.read(root.get_child("tools", "tools.json")))
        compiler_targets = {chip: True for tool in manifest.get("tools", []) if tool.get("name", "").endswith("-elf") for chip in tool.get("supported_targets", [])}
        chips = [chip for chip in chips if chip in compiler_targets]
        if not chips:
            fail("SDK contains no supported target toolchains: " + descriptor)
        tools = {}
        for chip in chips:
            name = "esp_tools_" + str(hash(sdk["identity"])).replace("-", "n") + "_" + chip + "_" + host.replace("-", "_")
            request = esp_idf_select_toolset(ctx, release_label, chip, host)
            esp_idf_bind_toolset(ctx, name, request, [], shared)
            tools[chip] = "@" + name + "//:tools"
        entries.append(dict(key = sdk["identity"], release = str(release_label), host = host, import_runtime = imported, runtime = selected_runtime, import_metadata = metadata, toolsets = tools))
    runtimes = {}
    for entry in entries:
        if entry["runtime"] in runtimes:
            fail("SDK execution runtimes require distinct owned bindings: " + entry["runtime"])
        runtimes[entry["runtime"]] = json.encode(entry)
    esp_idf_execution_registry(name = "esp_execution_tools", runtimes = runtimes, toolsets = {target.rsplit(":", 1)[0] + ":toolset.json": entry["key"] + "|" + chip for entry in entries for chip, target in entry["toolsets"].items()})
    esp_idf_runtime_registration(name = "esp_idf_toolchains", registry = "@esp_execution_tools//:registry.json")
    esp_idf_declare_shared(shared)
    return ctx.extension_metadata(reproducible = True)

esp_idf_sdk_tools = module_extension(
    implementation = _esp_idf_execution_extension_impl,
    os_dependent = True,
    arch_dependent = True,
)
