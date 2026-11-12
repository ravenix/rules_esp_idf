"""Materialize selected tools independently of SDK target/release selection."""

load("//esp_idf/private/repositories:host_platforms.bzl", "esp_idf_host_platform")

def _esp_idf_install(ctx, tool, destination):
    ctx.report_progress("Installing " + tool["name"] + " " + tool["version"] + " from SDK tools.json")
    archive = "_downloads/" + tool["name"] + "/" + tool["archive"]
    ctx.download(url = tool["url"], output = archive, sha256 = tool["sha256"])
    if tool["strip_container_dirs"]:
        unpack = "_unpack/" + tool["name"]
        ctx.extract(archive = archive, output = unpack)
        root = ctx.path(unpack)
        prefix = []
        for _ in range(tool["strip_container_dirs"]):
            children = root.readdir()
            if len(children) != 1 or not children[0].is_dir:
                fail("Expected a single container directory for " + tool["name"])
            root = children[0]
            prefix.append(root.basename)
        ctx.delete(unpack)
        ctx.extract(archive = archive, output = destination, stripPrefix = "/".join(prefix))
    else:
        ctx.extract(archive = archive, output = destination)

    # Retain the entire distribution, including CMake modules and GCC sysroots.
    return ctx.path(destination or ".")

def _esp_idf_toolset_impl(ctx):
    tools = json.decode(ctx.attr.resolved)
    compiler_name = ctx.attr.compiler
    triple = ctx.attr.triple
    host = esp_idf_host_platform(ctx.attr.host)
    roots = {}
    for name, tool in tools.items():
        destination = "" if name == compiler_name else name + "/"
        roots[name] = _esp_idf_install(ctx, tool, destination)
    executables = {}
    for name, executable in [(compiler_name, triple + "-gcc"), ("cmake", "cmake"), ("ninja", "ninja")]:
        executable += host.executable_suffix
        candidates = [roots[name].get_child("/".join([part for part in [path, executable] if part])) for path in tools[name]["export_paths"]]
        candidates = [path for path in candidates if path.exists and not path.is_dir]
        if len(candidates) != 1:
            fail("Expected one executable in export_paths for " + name + " under " + str(roots[name]))
        executables[name] = str(candidates[0])[len(str(ctx.path("."))) + 1:]

    # GCC's release identifier is not its builtin-include version. Inspect the
    # actual distribution rather than guessing from esp-<version>_<date>.
    gcc_root = roots[compiler_name].get_child(compiler_name, "lib", "gcc")
    sysroot_triple = triple if gcc_root.get_child(triple).exists else compiler_name
    versions = gcc_root.get_child(sysroot_triple).readdir()
    if len(versions) != 1 or not versions[0].is_dir:
        fail("Expected one GCC builtin-include version directory")
    gcc_version = versions[0].basename
    libc = "picolibc" if roots[compiler_name].get_child(compiler_name, "picolibc").exists else "newlib"
    build = "load(" + repr(str(ctx.attr.compiler_rules)) + ', "esp_idf_cc_toolchain")\n'
    build += 'package(default_visibility = ["//visibility:public"])\n'
    build += 'esp_idf_cc_toolchain(name = "cc_toolchain", distribution = ' + repr(compiler_name) + ", triple = " + repr(triple) + ", sysroot_triple = " + repr(sysroot_triple) + ", libc = " + repr(libc) + ", version = " + repr(gcc_version) + ", cpu = " + repr(ctx.attr.cpu) + ", abi = " + repr(ctx.attr.abi) + ", host = " + repr(ctx.attr.host) + ")\n"
    constraints = [str(Label("@platforms//cpu:" + ctx.attr.cpu)), str(Label("@platforms//os:none")), ":chip", ":toolset"]
    build += 'constraint_value(name = "chip", constraint_setting = ' + repr(str(Label("//esp_idf/constraints:esp_chip"))) + ")\n"
    host_constraints = host.constraints
    build += 'constraint_value(name = "toolset", constraint_setting = ' + repr(str(Label("//esp_idf/constraints:esp_toolset"))) + ")\n"
    build += 'platform(name = "platform", constraint_values = ' + repr(constraints) + ")\n"
    build += 'toolchain(name = "toolchain", toolchain = ":cc_toolchain", toolchain_type = "@bazel_tools//tools/cpp:toolchain_type", exec_compatible_with = ' + repr(host_constraints) + ", target_compatible_with = " + repr(constraints) + ")\n"
    build += "exports_files(" + repr(list(executables.values()) + ["toolset.json"]) + ")\n"
    ctx.file("BUILD.bazel", build)

    # The repository context supplies its actual canonical identity.
    # buildifier: disable=canonical-repository
    labels = {role: "@@" + ctx.name + "//:" + executables[name] for role, name in [("compiler", compiler_name), ("cmake", "cmake"), ("ninja", "ninja")]}
    ctx.file("toolset.json", json.encode_indent(dict(schema = 1, manifest = str(ctx.attr.manifest), manifest_content = ctx.read(ctx.attr.manifest), chip = ctx.attr.chip, host = ctx.attr.host, compiler = compiler_name, triple = triple, cpu = ctx.attr.cpu, abi = ctx.attr.abi, sysroot_triple = sysroot_triple, libc = libc, tools = tools, labels = labels, gcc_version = gcc_version)) + "\n")
    ctx.delete("_downloads")
    return ctx.repo_metadata(reproducible = True)

esp_idf_toolset_repository = repository_rule(
    implementation = _esp_idf_toolset_impl,
    attrs = {
        "resolved": attr.string(mandatory = True),
        "compiler": attr.string(mandatory = True, doc = "Declared compiler executable matching the selected distribution contract."),
        "triple": attr.string(mandatory = True),
        "cpu": attr.string(mandatory = True),
        "abi": attr.string(mandatory = True),
        "manifest": attr.label(mandatory = True, allow_single_file = True, doc = "SDK-owned tools.json input; checked against the selected SDK sources."),
        "chip": attr.string(mandatory = True, doc = "SDK chip identifier; selected once during module setup."),
        "host": attr.string(mandatory = True, doc = "ESP-IDF executable-host identifier, including ARM floating-point ABI."),
        "compiler_rules": attr.label(default = Label("//esp_idf/toolchains:cc_toolchain.bzl")),
    },
)

# Shared distribution rules deliberately load no release/target selection code.
def _esp_idf_distribution_impl(ctx):
    tool = json.decode(ctx.attr.tool)
    host = esp_idf_host_platform(ctx.attr.host)
    _esp_idf_install(ctx, tool, "")
    if ctx.attr.compiler:
        distribution = tool["name"]
        gcc = ctx.path(distribution + "/lib/gcc")
        roots = gcc.readdir()
        if len(roots) != 1:
            fail("Expected one GCC sysroot triple")
        versions = roots[0].readdir()
        if len(versions) != 1 or not versions[0].is_dir:
            fail("Expected one GCC builtin-include version")
        suffix = "-gcc" + host.executable_suffix
        triples = sorted([p.basename[:-len(suffix)] for p in ctx.path(distribution + "/bin").readdir() if p.basename.endswith(suffix)])
        if not triples:
            fail("Compiler distribution contains no GCC executables")
        metadata = dict(host = host.name, distribution = distribution, triples = triples, sysroot_triple = roots[0].basename, gcc_version = versions[0].basename, libc = "picolibc" if ctx.path(distribution + "/picolibc").exists else "newlib")
        ctx.file("distribution.json", json.encode(metadata) + "\n")
        ctx.file("BUILD.bazel", "load(" + repr(str(ctx.attr.compiler_rules)) + ', "esp_idf_compiler_distribution")\npackage(default_visibility=["//visibility:public"])\nesp_idf_compiler_distribution(descriptor=' + repr(metadata) + ')\nexports_files(["distribution.json"])\n')
    else:
        ctx.file("distribution.json", json.encode(dict(name = tool["name"])) + "\n")
        ctx.file("BUILD.bazel", 'package(default_visibility=["//visibility:public"])\nexports_files(glob(["**"]))\nfilegroup(name="all_files", srcs=glob(["**"]))\n')
    ctx.delete("_downloads")
    return ctx.repo_metadata(reproducible = True)

esp_idf_distribution_repository = repository_rule(implementation = _esp_idf_distribution_impl, attrs = {
    "tool": attr.string(mandatory = True),
    "compiler": attr.bool(doc = "Declared compiler executable matching the selected distribution contract."),
    "host": attr.string(mandatory = True, doc = "ESP-IDF executable-host identifier, including ARM floating-point ABI."),
    "compiler_rules": attr.label(default = Label("//esp_idf/toolchains:cc_toolchain.bzl")),
})

def _esp_idf_chip_impl(ctx):
    ctx.file("BUILD.bazel", 'package(default_visibility=["//visibility:public"])\nconstraint_value(name="chip", constraint_setting=' + repr(str(Label("//esp_idf/constraints:esp_chip"))) + ")\n")
    return ctx.repo_metadata(reproducible = True)

esp_idf_chip_repository = repository_rule(implementation = _esp_idf_chip_impl)
