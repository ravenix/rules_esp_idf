"""Chip-bound compilation, archive, link and image actions."""

load("//esp_idf/toolchains:execution.bzl", "ESP_IDF_EXECUTION_TYPE")
load(":actions.bzl", "esp_idf_build_action")
load(":compilation.bzl", "esp_idf_compilation_actions")
load(":embedded.bzl", "esp_idf_embedded_actions")
load(":generators.bzl", "esp_idf_generator_actions")
load(":linking.bzl", "esp_idf_link_actions")
load(":providers.bzl", "EspIdfCompilationInfo", "EspIdfConfigInfo", "EspIdfImageInfo", "EspIdfPartitionTableInfo", "EspIdfSecurityInfo", "EspIdfSigningKeyInfo")
load(":security.bzl", "esp_idf_signing_actions")

# Origin: root BUILD.bazel:chip.
# Rationale: Chip transition setting label; SDK metadata determines supported chips.
_ESP_IDF_CHIP = str(Label("//:chip"))

def _esp_idf_chip_transition_impl(_settings, attr):
    return {_ESP_IDF_CHIP: attr.chip}

_esp_idf_chip_transition = transition(implementation = _esp_idf_chip_transition_impl, inputs = [], outputs = [_ESP_IDF_CHIP])

def _esp_idf_base_image_impl(ctx):
    base = ctx.attr.base
    config = base[EspIdfConfigInfo]
    if config.chip != ctx.attr.chip:
        fail("Image and base must use the same explicit chip")
    if EspIdfSecurityInfo in base or not ctx.attr.signing_keys:
        fail("An image signing variant requires an unsigned base and explicit signing_keys")
    original = base[EspIdfImageInfo]
    security = esp_idf_signing_actions(ctx, config, original.binary, "image", [target[EspIdfSigningKeyInfo] for target in ctx.attr.signing_keys])
    groups = {name: getattr(base[OutputGroupInfo], name) for name in ["esp_idf_compile_plan", "esp_idf_objects", "esp_idf_archives", "esp_idf_elf", "esp_idf_partition_table", "esp_idf_deployment_partition_table", "esp_idf_layout_evidence"]}
    groups.update(esp_idf_binary = depset([security.binary]), esp_idf_signature_evidence = depset([security.evidence] + security.public_keys))
    return [
        config,
        base[EspIdfPartitionTableInfo],
        base[EspIdfCompilationInfo],
        security,
        EspIdfImageInfo(binary = security.binary, elf = original.elf, map = original.map, name = ctx.label.name.rsplit("/", 1)[-1], size_policy = original.size_policy),
        DefaultInfo(files = depset([original.elf, original.map, security.binary])),
        OutputGroupInfo(**groups),
    ]

def _esp_idf_image_impl(ctx):
    if bool(ctx.attr.base) == bool(ctx.attr.config):
        fail("Image requires exactly one of config or an unsigned base image")
    if ctx.attr.base:
        return _esp_idf_base_image_impl(ctx)
    config = ctx.attr.config[EspIdfConfigInfo]
    if config.chip != ctx.attr.chip:
        fail("Image and build configuration must use the same chip")
    nodes = dict(config.declarations.nodes)
    roots = list(config.declarations.roots)
    files = [config.declarations.files]
    for node in nodes.values():
        if node.get("sdk") and node["sdk"] != config.sdk.identity:
            fail("SDK component belongs to a different SDK: " + node["sdk"])
    embedded = esp_idf_embedded_actions(ctx, config, nodes, files)
    nodes = embedded.nodes
    files.append(embedded.files)
    name = ctx.label.name.rsplit("/", 1)[-1]
    table = ctx.attr.config[EspIdfPartitionTableInfo]
    sources = depset(config.cmake_resources.keys() + getattr(config, "public_inputs", []), transitive = files + [config.sdk.files] + [item.files for item in config.imports.values()] + [item.files for item in config.catalogs.values()] + ([config.project.files] if config.project else []))
    plan = ctx.actions.declare_directory("_esp_idf_internal/" + ctx.label.name + "/compile_plan")
    generated = ctx.actions.declare_directory(ctx.label.name + "/generated_sources")
    objects = ctx.actions.declare_directory(ctx.label.name + "/objects")
    archives = ctx.actions.declare_directory(ctx.label.name + "/archives")
    index = ctx.actions.declare_file("_esp_idf_internal/" + ctx.label.name + "/archive_index.json")
    sdk_source_index = ctx.actions.declare_file("_esp_idf_internal/" + ctx.label.name + "/sdk_source_index.json")
    source_index = ctx.actions.declare_file("_esp_idf_internal/" + ctx.label.name + "/source_index.json")
    link_source_index = ctx.actions.declare_file("_esp_idf_internal/" + ctx.label.name + "/link_source_index.json")
    image_recipe = ctx.actions.declare_file("_esp_idf_internal/" + ctx.label.name + "/image_recipe.json")
    projected_nodes = {key: {field: value for field, value in node.items() if field not in ["kconfigs", "project_kconfigs", "kconfig_inputs"]} for key, node in nodes.items()}
    esp_idf_generator_actions(ctx, config, sources, projected_nodes, roots, generated)
    sdk_sources = depset(transitive = [config.sdk.files] + [item.files for item in config.imports.values()] + [item.files for item in config.catalogs.values()] + ([config.project.files] if config.project else []))
    esp_idf_build_action(ctx, config, "source_index", dict(static = True, files = [file.path for file in sdk_sources.to_list()], directories = [file.path for file in sdk_sources.to_list() if file.is_directory], output = sdk_source_index.path), sdk_sources.to_list(), [sdk_source_index], "EspIdfSdkSourceIndex")
    native_sources = depset(config.cmake_resources.keys() + getattr(config, "public_inputs", []), transitive = files)
    esp_idf_build_action(ctx, config, "source_index", dict(model = config.model.path, directory = config.directory.path, generated = generated.path, base_index = sdk_source_index.path, output = source_index.path, link_index = link_source_index.path, files = [file.path for file in native_sources.to_list()], native_files = [file.path for file in depset(transitive = files).to_list()], directories = [file.path for file in native_sources.to_list() if file.is_directory] + [config.directory.path, generated.path], native_directories = [file.path for file in depset(transitive = files).to_list() if file.is_directory], textual_inputs = config.directory.path + "/textual_inputs.json"), config.files.to_list() + [generated, sdk_source_index] + native_sources.to_list(), [source_index, link_source_index], "EspIdfSourceIndex")
    esp_idf_build_action(ctx, config, "plan", dict(model = config.model.path, directory = config.directory.path, generated = generated.path, nodes = projected_nodes, roots = roots, output = plan.path, objects = objects.path, archives = archives.path, index = index.path, source_index = source_index.path, image_recipe = image_recipe.path), [config.model, source_index], [plan, index, image_recipe], "EspIdfCompilePlan")
    esp_idf_compilation_actions(ctx, config, plan, generated, sources, objects, archives)
    elf = ctx.actions.declare_file(ctx.label.name + "/" + name + ".elf")
    mapfile = ctx.actions.declare_file(ctx.label.name + "/" + name + ".map")
    esp_idf_link_actions(ctx, config, depset(transitive = files), depset(config.kconfig_inputs + config.cmake_resources.keys(), transitive = [depset([config.directory]), config.sdk.files] + [item.files for item in config.imports.values()] + [item.files for item in config.catalogs.values()] + ([config.project.files] if config.project else [])), index, source_index, link_source_index, archives, elf, mapfile)
    binary = ctx.actions.declare_file(ctx.label.name + "/" + name + ".bin")
    esp_idf_build_action(ctx, config, "artifact", dict(operation = "image", recipe = image_recipe.path, elf = elf.path, output = binary.path), [image_recipe, elf], [binary], "EspIdfImage")
    security = esp_idf_signing_actions(ctx, config, binary, "image", [target[EspIdfSigningKeyInfo] for target in ctx.attr.signing_keys]) if ctx.attr.signing_keys else None
    binary = security.binary if security else binary
    return [
        DefaultInfo(files = depset([elf, mapfile, binary])),
        config,
        table,
        EspIdfCompilationInfo(plan = plan, generated = generated, objects = objects, archives = archives, index = index),
        OutputGroupInfo(
            esp_idf_compile_plan = depset([plan, index]),
            esp_idf_objects = depset([objects]),
            esp_idf_archives = depset([archives]),
            esp_idf_elf = depset([elf, mapfile]),
            esp_idf_binary = depset([binary]),
            esp_idf_partition_table = depset([table.binary]),
            esp_idf_deployment_partition_table = depset([table.deployment_binary]),
            esp_idf_layout_evidence = depset([table.descriptor]),
            esp_idf_signature_evidence = depset([security.evidence] + security.public_keys if security else []),
        ),
        EspIdfImageInfo(binary = binary, elf = elf, map = mapfile, name = name, size_policy = config.model),
    ] + ([security] if security else [])

_esp_idf_image_rule = rule(
    doc = "Build an ELF, linker map and ESP-IDF binary image for an explicit chip.",
    implementation = _esp_idf_image_impl,
    cfg = _esp_idf_chip_transition,
    attrs = {
        "config": attr.label(providers = [EspIdfConfigInfo, EspIdfPartitionTableInfo]),
        "base": attr.label(providers = [EspIdfImageInfo, EspIdfConfigInfo, EspIdfPartitionTableInfo, EspIdfCompilationInfo], doc = "Optional original unsigned image for alternative signing selections; shares its conversion/ELF/compilation owner. Exclusive with config."),
        "chip": attr.string(mandatory = True),
        "signing_keys": attr.label_list(providers = [EspIdfSigningKeyInfo], doc = "Ordered explicit local-key bindings; empty preserves unsigned conversion. ELF-only demand never requests signing."),
        "_allowlist_function_transition": attr.label(default = "@bazel_tools//tools/allowlists/function_transition_allowlist"),
    },
    toolchains = [ESP_IDF_EXECUTION_TYPE],
)

def _esp_idf_image_macro(name, visibility, chip, **kwargs):
    _esp_idf_image_rule(name = name, visibility = visibility, chip = chip, **kwargs)

esp_idf_image = macro(
    implementation = _esp_idf_image_macro,
    inherit_attrs = _esp_idf_image_rule,
    attrs = {"chip": attr.string(mandatory = True, configurable = False)},
)
