"""Chip-bound compilation, archive, link and image actions."""

load("//esp_idf/toolchains:execution.bzl", "ESP_IDF_EXECUTION_TYPE")
load(":actions.bzl", "esp_idf_build_action")
load(":compilation.bzl", "esp_idf_compilation_actions")
load(":embedded.bzl", "esp_idf_embedded_actions")
load(":generators.bzl", "esp_idf_generator_actions")
load(":providers.bzl", "EspIdfCompilationInfo", "EspIdfConfigInfo", "EspIdfImageInfo", "EspIdfPartitionTableInfo")

_ESP_IDF_CHIP = str(Label("//:chip"))

def _esp_idf_chip_transition_impl(_settings, attr):
    return {_ESP_IDF_CHIP: attr.chip}

_esp_idf_chip_transition = transition(implementation = _esp_idf_chip_transition_impl, inputs = [], outputs = [_ESP_IDF_CHIP])

def _esp_idf_image_impl(ctx):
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
    sources = depset(config.cmake_resources.keys(), transitive = files + [config.sdk.files] + [item.files for item in config.imports.values()] + [item.files for item in config.catalogs.values()] + ([config.project.files] if config.project else []))
    plan = ctx.actions.declare_directory("_esp_idf_internal/" + ctx.label.name + "/compile_plan")
    generated = ctx.actions.declare_directory(ctx.label.name + "/generated_sources")
    objects = ctx.actions.declare_directory(ctx.label.name + "/objects")
    archives = ctx.actions.declare_directory(ctx.label.name + "/archives")
    index = ctx.actions.declare_file("_esp_idf_internal/" + ctx.label.name + "/archive_index.json")
    projected_nodes = {key: {field: value for field, value in node.items() if field not in ["kconfigs", "project_kconfigs", "kconfig_inputs"]} for key, node in nodes.items()}
    esp_idf_generator_actions(ctx, config, sources, projected_nodes, roots, generated)
    esp_idf_build_action(ctx, config, "plan", dict(model = config.model.path, directory = config.directory.path, generated = generated.path, nodes = projected_nodes, roots = roots, output = plan.path, objects = objects.path, archives = archives.path, index = index.path, files = [file.path for file in sources.to_list()], native_files = [file.path for file in depset(transitive = files).to_list()], directories = [file.path for file in sources.to_list() if file.is_directory] + [config.directory.path, generated.path], native_directories = [file.path for file in depset(transitive = files).to_list() if file.is_directory], textual_inputs = config.directory.path + "/textual_inputs.json"), config.files.to_list() + [generated] + sources.to_list(), [plan, index], "EspIdfCompilePlan")
    esp_idf_compilation_actions(ctx, config, plan, generated, sources, objects, archives)
    elf = ctx.actions.declare_file(ctx.label.name + "/" + name + ".elf")
    mapfile = ctx.actions.declare_file(ctx.label.name + "/" + name + ".map")
    esp_idf_build_action(ctx, config, "link", dict(model = config.model.path, directory = config.directory.path, archives = archives.path, index = index.path, elf = elf.path, map = mapfile.path), [archives, index] + config.files.to_list() + config.kconfig_inputs + depset(transitive = files).to_list() + config.sdk.files.to_list() + depset(transitive = [item.files for item in config.imports.values()] + [item.files for item in config.catalogs.values()] + ([config.project.files] if config.project else [])).to_list(), [elf, mapfile], "EspIdfLink")
    binary = ctx.actions.declare_file(ctx.label.name + "/" + name + ".bin")
    esp_idf_build_action(ctx, config, "artifact", dict(operation = "image", model = config.model.path, elf = elf.path, output = binary.path), [config.model, elf], [binary], "EspIdfImage")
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
            esp_idf_layout_evidence = depset([table.descriptor]),
        ),
        EspIdfImageInfo(binary = binary, elf = elf, map = mapfile, name = name, size_policy = config.model),
    ]

_esp_idf_image_rule = rule(
    doc = "Build an ELF, linker map and ESP-IDF binary image for an explicit chip.",
    implementation = _esp_idf_image_impl,
    cfg = _esp_idf_chip_transition,
    attrs = {
        "config": attr.label(mandatory = True, providers = [EspIdfConfigInfo, EspIdfPartitionTableInfo]),
        "chip": attr.string(mandatory = True),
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
