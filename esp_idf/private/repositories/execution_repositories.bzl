"""SDK runtime bindings resolved in the action's execution configuration."""

def _esp_idf_impl(ctx):
    body = "load(" + repr(str(Label("//esp_idf/toolchains:execution.bzl"))) + ', "esp_idf_runtime_tools", "esp_idf_execution_tools")\n'
    body += 'package(default_visibility=["//visibility:public"])\n'
    by_host = {}
    imports, python_metadata = {}, {}
    declared = {}
    for index, label in enumerate(ctx.attr.toolsets):
        body += "alias(name=" + repr("toolset_" + str(index)) + ", actual=" + repr(str(label)) + ")\n"
    choices = {"//conditions:default": {}}
    for label, key in ctx.attr.toolsets.items():
        chip = key.rsplit("|", 1)[1]
        choices.setdefault(":chip_" + chip, {})[str(label.same_package_label("tools"))] = key
    for chip in sorted({key.rsplit("|", 1)[1]: True for key in ctx.attr.toolsets.values()}):
        body += "config_setting(name=" + repr("chip_" + chip) + ", flag_values={" + repr(str(Label("//:chip"))) + ":" + repr(chip) + "})\n"
    for runtime_label, content in ctx.attr.runtimes.items():
        entry = json.decode(content)

        # Repository generation binds labels only. Runtime installation belongs
        # to the selected configured tool, never to toolchain registration.
        host = entry["host"]
        key = entry["key"]
        imports[key] = entry["import_runtime"]
        python_metadata[key] = entry["import_metadata"]
        specification = dict(tool = str(runtime_label.same_package_label("action_tools")), host = host, release = entry["release"])
        name = "runtime_" + str(hash(json.encode([specification, key]))).replace("-", "n")
        if name in declared and declared[name] != (specification, key):
            fail("Execution runtime identity collision")
        if name not in declared:
            body += "esp_idf_runtime_tools(name=" + repr(name) + ", " + ", ".join([field + "=" + repr(value) for field, value in specification.items()]) + ")\n"
            declared[name] = (specification, key)
        runtimes = by_host.setdefault(host, {})
        if key in runtimes and runtimes[key] != ":" + name:
            fail("Conflicting runtime bindings for SDK on " + host)
        runtimes[key] = ":" + name
    registry = {}
    for host, runtimes in sorted(by_host.items()):
        name = "execution_" + host.replace("-", "_")
        body += "esp_idf_execution_tools(name=" + repr(name) + ", host=" + repr(host) + ", runtimes=" + repr({target: key for key, target in runtimes.items()}) + ", toolsets=" + "select(" + repr(choices) + ")" + ", imports=" + repr(imports) + ", python_metadata=" + repr(python_metadata) + ")\n"

        # buildifier: disable=canonical-repository
        registry[host] = "@@" + ctx.name + "//:" + name
    ctx.file("registry.json", json.encode(registry) + "\n")
    ctx.file("BUILD.bazel", body + 'exports_files(["registry.json"])\n')
    return ctx.repo_metadata(reproducible = True)

esp_idf_execution_registry = repository_rule(implementation = _esp_idf_impl, attrs = {"toolsets": attr.label_keyed_string_dict(allow_files = True), "runtimes": attr.label_keyed_string_dict(doc = "Resolved runtime labels with SDK/host declarations; never read during registration.")})
