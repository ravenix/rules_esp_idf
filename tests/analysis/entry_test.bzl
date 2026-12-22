"""Production provider and action-phase contracts."""

load("@bazel_skylib//lib:unittest.bzl", "analysistest", "asserts")
load("//esp_idf:providers.bzl", "EspIdfConfigInfo", "EspIdfDeclarationInfo", "EspIdfImageInfo", "EspIdfPartitionInfo", "EspIdfPartitionTableInfo", "EspIdfProjectInfo")

def _esp_idf_config_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)
    config = target[EspIdfConfigInfo]
    asserts.equals(env, "fixture", config.chip)
    actions = [action for action in analysistest.target_actions(env) if action.mnemonic == "EspIdfConfigure"]
    asserts.equals(env, 1, len(actions))
    inputs = [file.basename for file in actions[0].inputs.to_list()]
    asserts.true(env, "idf_component.yml" in inputs)
    asserts.true(env, "Kconfig" in inputs)
    asserts.true(env, "partitions_singleapp.csv" in inputs)
    asserts.equals(env, ["component", "project"], sorted([root.role for root in config.kconfig_roots]))
    asserts.false(env, "native.c" in inputs)
    asserts.true(env, config.model in actions[0].outputs.to_list())
    asserts.equals(env, 1, len([action for action in analysistest.target_actions(env) if action.mnemonic == "EspIdfPartitionTable"]))
    grouped = [node for node in config.declarations.nodes.values() if node.get("kconfig_conditions")]
    asserts.equals(env, 1, len(grouped))
    return analysistest.end(env)

esp_idf_config_test = analysistest.make(_esp_idf_config_test_impl, config_settings = {str(Label("//:chip")): "fixture"})

def _esp_idf_import_references_test_impl(ctx):
    env = analysistest.begin(ctx)
    graph = analysistest.target_under_test(env)[EspIdfDeclarationInfo]
    references = [node for node in graph.nodes.values() if node["type"] == "import"]
    asserts.equals(env, 2, len(references))
    asserts.equals(env, 1, len(graph.manifests))
    asserts.true(env, any([node.get("sdk") == "fixture-sdk" for node in references]))
    asserts.true(env, any([node.get("identity") == "vendor/managed" for node in references]))
    asserts.equals(env, [], analysistest.target_actions(env))
    return analysistest.end(env)

esp_idf_import_references_test = analysistest.make(_esp_idf_import_references_test_impl)

def _esp_idf_cmake_input_path_test_impl(ctx):
    env = analysistest.begin(ctx)
    info = analysistest.target_under_test(env)[EspIdfConfigInfo]
    asserts.equals(env, ["first.csv", "second.csv"], sorted([item.path for item in info.cmake_resources.values()]))
    return analysistest.end(env)

esp_idf_cmake_input_path_test = analysistest.make(_esp_idf_cmake_input_path_test_impl, config_settings = {str(Label("//:chip")): "fixture"})

def _esp_idf_cmake_input_files_test_impl(ctx):
    env = analysistest.begin(ctx)
    info = analysistest.target_under_test(env)[EspIdfConfigInfo]
    asserts.equals(env, 2, len(info.cmake_resources))
    return analysistest.end(env)

esp_idf_cmake_input_files_test = analysistest.make(_esp_idf_cmake_input_files_test_impl, config_settings = {str(Label("//:chip")): "fixture"})

def _esp_idf_image_actions_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)
    actions = analysistest.target_actions(env)
    asserts.equals(env, 1, len([action for action in actions if action.mnemonic == "EspIdfCompilePlan"]))
    asserts.equals(env, 1, len([action for action in actions if action.mnemonic == "EspIdfSourceIndex"]))
    sdk_indexes = [action for action in actions if action.mnemonic == "EspIdfSdkSourceIndex"]
    asserts.equals(env, 1, len(sdk_indexes))
    asserts.false(env, "model.json" in [file.basename for file in sdk_indexes[0].inputs.to_list()])
    asserts.equals(env, 1, len([action for action in actions if action.mnemonic == "EspIdfLinkPlan"]))
    asserts.equals(env, 1, len([action for action in actions if action.mnemonic == "EspIdfLinkOutputs"]))
    asserts.equals(env, 1, len([action for action in actions if action.mnemonic == "EspIdfGeneratorPlan"]))
    asserts.true(env, EspIdfImageInfo in target)
    asserts.true(env, EspIdfConfigInfo in target)
    return analysistest.end(env)

esp_idf_image_actions_test = analysistest.make(_esp_idf_image_actions_test_impl)

def _esp_idf_declaration_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)
    graph = target[EspIdfDeclarationInfo]
    asserts.equals(env, 1, len(graph.manifests))
    asserts.equals(env, 1, len(graph.imports))
    asserts.true(env, any([node["type"] == "cc" for node in graph.nodes.values()]))
    asserts.equals(env, 3, len([node for node in graph.nodes.values() if node["type"] == "dependency_group"]))
    asserts.equals(env, 1, len([node for node in graph.nodes.values() if node.get("kconfig_conditions")]))
    asserts.equals(env, [], analysistest.target_actions(env))
    return analysistest.end(env)

esp_idf_declaration_test = analysistest.make(_esp_idf_declaration_test_impl)

def _esp_idf_invalid_condition_test_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.expect_failure(env, "Invalid Kconfig condition operator or operands")
    return analysistest.end(env)

esp_idf_invalid_condition_test = analysistest.make(_esp_idf_invalid_condition_test_impl, expect_failure = True)

def _esp_idf_image_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)
    asserts.true(env, EspIdfImageInfo in target)
    info = target[EspIdfImageInfo]
    asserts.equals(env, "fixture", target[EspIdfConfigInfo].chip)
    asserts.equals(env, ["image.bin", "image.elf", "image.map"], sorted([file.basename for file in target[DefaultInfo].files.to_list()]))
    asserts.equals(env, [info.elf, info.map], target[OutputGroupInfo].esp_idf_elf.to_list())
    asserts.equals(env, [info.binary], target[OutputGroupInfo].esp_idf_binary.to_list())
    actions = [action for action in analysistest.target_actions(env) if action.mnemonic == "EspIdfImage"]
    asserts.equals(env, 1, len(actions))
    asserts.false(env, any([file.basename == "first.csv" for file in actions[0].inputs.to_list()]))
    return analysistest.end(env)

esp_idf_image_test = analysistest.make(_esp_idf_image_test_impl)

def _esp_idf_unbound_test_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.expect_failure(env, "requires an explicit chip context")
    return analysistest.end(env)

esp_idf_unbound_test = analysistest.make(_esp_idf_unbound_test_impl, expect_failure = True)

EspIdfVariantProbeInfo = provider("Configured images sharing a declaration across chip contexts.", fields = ["configurations", "tables"])

def _esp_idf_variant_probe_impl(ctx):
    return [EspIdfVariantProbeInfo(configurations = [image[EspIdfConfigInfo] for image in ctx.attr.images], tables = [image[EspIdfPartitionTableInfo] for image in ctx.attr.images])]

esp_idf_variant_probe = rule(implementation = _esp_idf_variant_probe_impl, attrs = {"images": attr.label_list(providers = [EspIdfConfigInfo])})

def _esp_idf_variants_test_impl(ctx):
    env = analysistest.begin(ctx)
    configurations = analysistest.target_under_test(env)[EspIdfVariantProbeInfo].configurations
    first, same, other = configurations
    asserts.equals(env, "fixture", first.chip)
    asserts.equals(env, "other", other.chip)
    asserts.equals(env, first.model.path, same.model.path)
    asserts.true(env, first.model.path != other.model.path)
    first_table, same_table, other_table = analysistest.target_under_test(env)[EspIdfVariantProbeInfo].tables
    asserts.equals(env, first_table.binary.path, same_table.binary.path)
    asserts.true(env, first_table.binary.path != other_table.binary.path)

    # Configuration components resolve selects in the image's chip context.
    asserts.equals(env, ["-DFIXTURE"], [node for key, node in first.declarations.nodes.items() if key.endswith("//tests/analysis:selected")][0]["copts"])
    asserts.equals(env, ["-DOTHER"], [node for key, node in other.declarations.nodes.items() if key.endswith("//tests/analysis:selected")][0]["copts"])
    return analysistest.end(env)

esp_idf_variants_test = analysistest.make(_esp_idf_variants_test_impl)

def _esp_idf_native_version_missing_test_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.expect_failure(env, "Native project requires a nonempty project_version")
    return analysistest.end(env)

esp_idf_native_version_missing_test = analysistest.make(_esp_idf_native_version_missing_test_impl, expect_failure = True, config_settings = {str(Label("//:chip")): "fixture"})

def _esp_idf_project_manifest_test_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.true(env, bool(analysistest.target_under_test(env)[EspIdfConfigInfo].declarations.manifests))
    return analysistest.end(env)

esp_idf_project_manifest_test = analysistest.make(_esp_idf_project_manifest_test_impl)

def _esp_idf_invalid_package_test_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.expect_failure(env, "Package partitions must use the same SDK and chip")
    return analysistest.end(env)

esp_idf_invalid_package_test = analysistest.make(_esp_idf_invalid_package_test_impl, expect_failure = True)

def _esp_idf_package_metadata_test_impl(ctx):
    env = analysistest.begin(ctx)
    actions = [action for action in analysistest.target_actions(env) if action.mnemonic == "EspIdfPackage"]
    asserts.equals(env, 1, len(actions))
    asserts.true(env, any([file.basename == "model.json" for file in actions[0].inputs.to_list()]))
    asserts.true(env, any([file.basename == "validation.json" for file in actions[0].inputs.to_list()]))
    asserts.true(env, any([file.basename == "image.bin" for file in actions[0].inputs.to_list()]))
    return analysistest.end(env)

esp_idf_package_metadata_test = analysistest.make(_esp_idf_package_metadata_test_impl)

def _esp_idf_table_mismatch_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)
    asserts.true(env, EspIdfPartitionInfo in target)
    binding = target[EspIdfPartitionInfo]
    actions = analysistest.target_actions(env)
    checks = [action for action in actions if action.mnemonic == "EspIdfPartition"]
    asserts.equals(env, 1, len(checks))
    asserts.equals(env, [binding.validation], checks[0].outputs.to_list())
    asserts.equals(env, [binding.validation], target[DefaultInfo].files.to_list())
    asserts.true(env, binding.binary in checks[0].inputs.to_list())
    asserts.equals(env, "image.bin", binding.binary.basename)
    asserts.false(env, any([action.mnemonic == "Symlink" for action in actions]))
    return analysistest.end(env)

esp_idf_table_mismatch_test = analysistest.make(_esp_idf_table_mismatch_test_impl)

EspIdfPlacementProbeInfo = provider("Independent placements of the same image.", fields = ["bindings"])

def _esp_idf_placement_probe_impl(ctx):
    return [EspIdfPlacementProbeInfo(bindings = [target[EspIdfPartitionInfo] for target in ctx.attr.partitions])]

esp_idf_placement_probe = rule(implementation = _esp_idf_placement_probe_impl, attrs = {"partitions": attr.label_list(providers = [EspIdfPartitionInfo])})

def _esp_idf_shared_image_test_impl(ctx):
    env = analysistest.begin(ctx)
    first, other = analysistest.target_under_test(env)[EspIdfPlacementProbeInfo].bindings
    asserts.equals(env, first.binary, other.binary)
    asserts.equals(env, first.elf, other.elf)
    asserts.equals(env, first.map, other.map)
    asserts.true(env, first.validation != other.validation)
    asserts.true(env, first.partition != other.partition)
    asserts.equals(env, [], analysistest.target_actions(env))
    return analysistest.end(env)

esp_idf_shared_image_test = analysistest.make(_esp_idf_shared_image_test_impl)

def _esp_idf_invalid_data_table_test_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.expect_failure(env, "does not have mandatory providers")
    return analysistest.end(env)

esp_idf_invalid_data_table_test = analysistest.make(_esp_idf_invalid_data_table_test_impl, expect_failure = True)

def _esp_idf_project_kconfig_test_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.true(env, bool(analysistest.target_under_test(env)[EspIdfConfigInfo].kconfig_roots))
    return analysistest.end(env)

esp_idf_project_kconfig_test = analysistest.make(_esp_idf_project_kconfig_test_impl)

def _esp_idf_data_table_test_impl(ctx):
    env = analysistest.begin(ctx)
    actions = [action for action in analysistest.target_actions(env) if action.mnemonic == "EspIdfPartition"]
    asserts.equals(env, 1, len(actions))
    inputs = actions[0].inputs.to_list()
    asserts.true(env, any([file.basename == "partition_table.json" for file in inputs]))
    asserts.false(env, any([file.extension in ["elf", "map"] for file in inputs]))
    return analysistest.end(env)

esp_idf_data_table_test = analysistest.make(_esp_idf_data_table_test_impl)

def _esp_idf_native_resources_test_impl(ctx):
    env = analysistest.begin(ctx)
    actions = analysistest.target_actions(env)
    resources = [action for action in actions if action.mnemonic == "EspIdfEmbedData"]
    asserts.equals(env, 2, len(resources))
    for action in resources:
        inputs = [file.basename for file in action.inputs.to_list()]
        asserts.true(env, "native.c" in inputs or "idf_component.yml" in inputs)
        asserts.false(env, "model.json" in inputs)
        asserts.false(env, "CMakeLists.txt" in inputs)

    # Expanded link children are absent from this analysis API. Verify the
    # explicit fragment enters indexing, and planning consumes metadata only;
    # executed template tests assert the final linker File binding.
    source_index = [action for action in actions if action.mnemonic == "EspIdfSourceIndex"][0]
    asserts.true(env, "CMakeLists.txt" in [file.basename for file in source_index.inputs.to_list()])
    link_plan = [action for action in actions if action.mnemonic == "EspIdfLinkPlan"][0]
    asserts.false(env, "CMakeLists.txt" in [file.basename for file in link_plan.inputs.to_list()])
    return analysistest.end(env)

esp_idf_native_resources_test = analysistest.make(_esp_idf_native_resources_test_impl)

def _esp_idf_native_inputs_test_impl(ctx):
    env = analysistest.begin(ctx)
    declaration = [node for node in analysistest.target_under_test(env)[EspIdfConfigInfo].declarations.nodes.values() if node.get("name") == "native_resources"][0]
    asserts.equals(env, [], declaration["hdrs"])
    asserts.true(env, any([path.endswith("/internal") for path in declaration["local_includes"]]))
    asserts.true(env, any([path.endswith("/idf_component.yml") for path in declaration["textual_inputs"]]))
    configure = [action for action in analysistest.target_actions(env) if action.mnemonic == "EspIdfConfigure"][0]
    inputs = [file.basename for file in configure.inputs.to_list()]
    asserts.false(env, "native.c" in inputs)
    asserts.false(env, "idf_component.yml" in inputs)
    asserts.false(env, "CMakeLists.txt" in inputs)
    return analysistest.end(env)

esp_idf_native_inputs_test = analysistest.make(_esp_idf_native_inputs_test_impl, config_settings = {str(Label("//:chip")): "fixture"})

def _esp_idf_table_actions_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)
    table = target[EspIdfPartitionTableInfo]
    actions = analysistest.target_actions(env)
    asserts.equals(env, 1, len([action for action in actions if action.mnemonic == "EspIdfPartitionTable"]))
    for action in actions:
        asserts.false(env, action.mnemonic in ["EspIdfCompilePlan", "EspIdfCompile", "EspIdfArchive", "EspIdfLink", "EspIdfImage"])
        asserts.false(env, any([file.extension in ["elf", "map"] for file in action.inputs.to_list()]))
    asserts.equals(env, [table.binary], target[OutputGroupInfo].esp_idf_partition_table.to_list())
    asserts.false(env, table.binary in target[DefaultInfo].files.to_list())
    return analysistest.end(env)

esp_idf_table_actions_test = analysistest.make(_esp_idf_table_actions_test_impl, config_settings = {str(Label("//:chip")): "fixture"})

def _esp_idf_layout_inputs_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)
    table = target[EspIdfPartitionTableInfo]
    actions = analysistest.target_actions(env)
    asserts.false(env, any([action.mnemonic == "EspIdfSdkconfig" for action in actions]))
    configure = [action for action in actions if action.mnemonic == "EspIdfConfigure"][0]
    asserts.false(env, table.binary in configure.inputs.to_list())
    asserts.false(env, table.descriptor in configure.inputs.to_list())
    asserts.equals(env, target[EspIdfConfigInfo].files.to_list(), target[DefaultInfo].files.to_list())
    return analysistest.end(env)

esp_idf_layout_inputs_test = analysistest.make(_esp_idf_layout_inputs_test_impl, config_settings = {str(Label("//:chip")): "fixture"})

def _esp_idf_independent_config_test_impl(ctx):
    env = analysistest.begin(ctx)
    actions = [action for action in analysistest.target_actions(env) if action.mnemonic == "EspIdfConfigure"]
    inputs = actions[0].inputs.to_list()
    asserts.true(env, any([file.basename == "boot.defaults" for file in inputs]))
    asserts.false(env, any(["_esp_idf_internal/configuration/" in file.path for file in inputs]))
    asserts.false(env, any([file.basename in ["Kconfig.extra", "idf_component.yml"] for file in inputs]))
    asserts.false(env, any([file.basename in ["first.csv", "second.csv"] for file in inputs]))
    asserts.false(env, any([file.extension in ["elf", "map"] for file in inputs]))
    return analysistest.end(env)

esp_idf_independent_config_test = analysistest.make(_esp_idf_independent_config_test_impl, config_settings = {str(Label("//:chip")): "fixture"})

def _esp_idf_project_import_root_test_impl(ctx):
    env = analysistest.begin(ctx)
    project = analysistest.target_under_test(env)[EspIdfProjectInfo]
    asserts.equals(env, ["sdk:imported"], project.declarations.roots)
    asserts.equals(env, 1, len(project.imports))
    asserts.equals(env, "tests/analysis", project.directory)
    asserts.equals(env, [], analysistest.target_actions(env))
    asserts.equals(env, "1", project.project_version)
    return analysistest.end(env)

esp_idf_project_import_root_test = analysistest.make(_esp_idf_project_import_root_test_impl)

def _esp_idf_import_project_test_impl(ctx):
    env = analysistest.begin(ctx)
    project = analysistest.target_under_test(env)[EspIdfProjectInfo]
    asserts.equals(env, None, project.project_name)
    asserts.equals(env, None, project.project_version)
    asserts.equals(env, "CMakeLists.txt", project.root.basename)
    asserts.equals(env, "recover", project.cmake_target)
    asserts.equals(env, [], analysistest.target_actions(env))
    return analysistest.end(env)

esp_idf_import_project_test = analysistest.make(_esp_idf_import_project_test_impl)

def _esp_idf_layout_compatibility_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)
    binding = target[EspIdfPartitionInfo]
    actions = analysistest.target_actions(env)
    checks = [action for action in actions if action.mnemonic == "EspIdfLayoutCompatibility"]
    asserts.equals(env, 1, len(checks))
    asserts.equals(env, [binding.compatibility.evidence], checks[0].outputs.to_list())
    asserts.equals(env, [binding.compatibility.evidence], target[OutputGroupInfo].esp_idf_layout_evidence.to_list())
    for action in checks:
        asserts.false(env, any([file.extension in ["elf", "map", "bin"] and file != binding.table.binary for file in action.inputs.to_list()]))
    asserts.false(env, any([action.mnemonic == "EspIdfPartitionTable" for action in actions]))
    partition = [action for action in actions if action.mnemonic == "EspIdfPartition"][0]
    asserts.true(env, binding.compatibility.evidence in partition.inputs.to_list())
    return analysistest.end(env)

esp_idf_layout_compatibility_test = analysistest.make(_esp_idf_layout_compatibility_test_impl)

def _esp_idf_missing_layout_test_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.expect_failure(env, "Raw partition data requires an explicit layout image")
    return analysistest.end(env)

esp_idf_missing_layout_test = analysistest.make(_esp_idf_missing_layout_test_impl, expect_failure = True)

def _esp_idf_invalid_defaults_test_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.expect_failure(env, "defaults requires regular Files")
    return analysistest.end(env)

esp_idf_invalid_defaults_test = analysistest.make(_esp_idf_invalid_defaults_test_impl, expect_failure = True, config_settings = {str(Label("//:chip")): "fixture"})
