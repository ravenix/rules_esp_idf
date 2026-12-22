"""Target-contract bindings independent of archive extraction and SDK models."""

load("//esp_idf/private/repositories:compiler_compatibility.bzl", "esp_idf_compiler_contract", "esp_idf_compiler_family", "esp_idf_contract_key")
load("//esp_idf/private/repositories:host_platforms.bzl", "esp_idf_host_platform")

def _esp_idf_platform_impl(ctx):
    constraints = [str(label) for label in ctx.attr.constraints]
    body = 'package(default_visibility=["//visibility:public"])\n'
    if ctx.attr.family:
        family = json.decode(ctx.read(ctx.attr.family))
        platforms = {}
        for key, contract in sorted(family["contracts"].items()):
            values = constraints + [family["constraints"][key]]
            body += "platform(name=" + repr(key) + ", constraint_values=" + repr(values) + ")\n"

            # buildifier: disable=canonical-repository
            platforms[key] = dict(contract = contract, constraints = values, platform = "@@" + ctx.name + "//:" + key)
        ctx.file("platforms.json", json.encode(platforms) + "\n")
        body += 'exports_files(["platforms.json"])\n'
    else:
        body += 'platform(name="platform", constraint_values=' + repr(constraints) + ")\n"
    ctx.file("BUILD.bazel", body)
    return ctx.repo_metadata(reproducible = True)

esp_idf_platform_repository = repository_rule(implementation = _esp_idf_platform_impl, attrs = {"constraints": attr.label_list(doc = "Matching SDK Python constraints or semantic target constraints."), "family": attr.label(allow_single_file = True)})

def _esp_idf_binding_impl(ctx):
    request = json.decode(ctx.attr.request)
    host = esp_idf_host_platform(request["host"])
    metadata = json.decode(ctx.read(ctx.attr.compiler_metadata))
    if request["triple"] not in metadata["triples"]:
        fail("Requested GCC prefix is absent from compiler archive")
    contract = esp_idf_compiler_contract(esp_idf_compiler_family(request), metadata)
    constraints = [str(label) for label in ctx.attr.constraints]
    platform = str(ctx.attr.platform) if ctx.attr.platform else None
    if ctx.attr.platforms:
        selected = json.decode(ctx.read(ctx.attr.platforms))[esp_idf_contract_key(contract)]
        if selected["contract"] != contract:
            fail("Compiler compatibility identity collision")
        constraints, platform = selected["constraints"], selected["platform"]
    roots = {name: label for label, name in ctx.attr.roots.items()}
    labels = {}
    for role, name, executable in [("compiler", request["compiler"], request["triple"] + "-gcc"), ("cmake", "cmake", "cmake"), ("ninja", "ninja", "ninja")]:
        if name not in roots:
            continue
        executable += host.executable_suffix
        anchor = roots[name]
        root = ctx.path(anchor).dirname
        paths = ["/".join([part for part in [path, executable] if part]) for path in request["tools"][name]["export_paths"]]
        candidates = [path for path in paths if root.get_child(path).exists and not root.get_child(path).is_dir]
        if len(candidates) != 1:
            fail("Expected one executable in export_paths for " + name)
        labels[role] = str(anchor).rsplit(":", 1)[0] + ":" + candidates[0]
    descriptor = dict(request, compiler_contract = contract, schema = 1, kind = "esp_idf_toolset", labels = labels, roots = {key: str(label) for key, label in roots.items()}, sysroot_triple = metadata["sysroot_triple"], gcc_version = metadata["gcc_version"], libc = metadata["libc"], platform = platform, chip_constraint = str(ctx.attr.chip_constraint), constraints = constraints, cc_toolchain = str(ctx.attr.cc_toolchain))
    ctx.file("toolset.json", json.encode_indent(descriptor) + "\n")
    ctx.file("BUILD.bazel", 'package(default_visibility=["//visibility:public"])\nexports_files(["toolset.json"])\nalias(name="chip", actual=' + repr(str(ctx.attr.chip_constraint)) + ')\nalias(name="platform", actual=' + repr(platform) + ')\nalias(name="cc_toolchain", actual=' + repr(str(ctx.attr.cc_toolchain)) + ")\n")
    build = ctx.read("BUILD.bazel")
    build = "load(" + repr(str(Label("//esp_idf/private/rules:toolsets.bzl"))) + ', "esp_idf_toolset")\n' + build
    if "cmake" in labels:
        build += "esp_idf_toolset(name=\"tools\", compiler=" + repr(labels["compiler"]) + ", cmake=" + repr(labels["cmake"]) + ", ninja=" + repr(labels["ninja"]) + ", files=" + repr([str(label).rsplit(":", 1)[0] + ":all_files" for label in roots.values()]) + ", compiler_files=" + repr([str(label).rsplit(":", 1)[0] + ":all_files" for name, label in roots.items() if name not in ["cmake", "ninja"]]) + ", roots=" + repr({str(label): name for name, label in roots.items()}) + ", export_vars=" + repr(json.encode({name: tool["export_vars"] for name, tool in request["tools"].items()})) + ", host=" + repr(host.name) + ", contract=" + repr(json.encode(contract)) + ")\n"
    ctx.file("BUILD.bazel", build)
    return ctx.repo_metadata(reproducible = True)

esp_idf_toolset_binding = repository_rule(implementation = _esp_idf_binding_impl, attrs = {
    "request": attr.string(mandatory = True),
    "compiler_metadata": attr.label(mandatory = True, allow_single_file = True),
    "roots": attr.label_keyed_string_dict(mandatory = True, doc = "Mapping of declared root anchors to stable logical path tokens."),
    "platform": attr.label(doc = "Semantic target platform; execution-platform selection remains independent."),
    "platforms": attr.label(allow_single_file = True),
    "chip_constraint": attr.label(mandatory = True),
    "constraints": attr.label_list(mandatory = True, doc = "Matching SDK Python constraints or semantic target constraints."),
    "cc_toolchain": attr.label(mandatory = True),
})

def _esp_idf_family_impl(ctx):
    family = json.decode(ctx.attr.spec)
    contracts, constraints = {}, {}
    body = 'package(default_visibility=["//visibility:public"])\n'
    for payload in ctx.attr.payloads:
        contract = esp_idf_compiler_contract(family, json.decode(ctx.read(payload)))
        if not contract["target_digest"]:
            fail("Managed compiler family requires an inspected target payload")
        key = esp_idf_contract_key(contract)
        if key in contracts and contracts[key] != contract:
            fail("Compiler compatibility identity collision")
        contracts[key] = contract
    for key in sorted(contracts):
        body += "constraint_value(name=" + repr(key) + ", constraint_setting=" + repr(str(Label("//esp_idf/constraints:esp_toolset"))) + ")\n"

        # buildifier: disable=canonical-repository
        constraints[key] = "@@" + ctx.name + "//:" + key
    ctx.file("contracts.json", json.encode(dict(contracts = contracts, constraints = constraints)) + "\n")
    ctx.file("BUILD.bazel", body + 'exports_files(["contracts.json"])\n')
    return ctx.repo_metadata(reproducible = True)

esp_idf_compiler_family_repository = repository_rule(implementation = _esp_idf_family_impl, attrs = {"spec": attr.string(mandatory = True), "payloads": attr.label_list(allow_files = True)})
