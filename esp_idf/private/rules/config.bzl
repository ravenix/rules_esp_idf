"""Independent CMake configuration and demand-driven native layout artifacts."""

load("//esp_idf/toolchains:execution.bzl", "ESP_IDF_EXECUTION_TYPE")
load("//esp_idf/toolchains:settings.bzl", "EspIdfChipSettingInfo")
load(":actions.bzl", "esp_idf_build_action")
load(":component_inputs.bzl", "esp_idf_cmake_resources")
load(":declarations.bzl", "esp_idf_merge_declarations")
load(":embedded.bzl", "esp_idf_configuration_declarations")
load(":generators.bzl", "esp_idf_publication_generators")
load(":partition_tables.bzl", "esp_idf_layout_action")
load(":providers.bzl", "EspIdfConfigInfo", "EspIdfDeclarationInfo", "EspIdfImportInfo", "EspIdfProjectInfo", "EspIdfSdkSourceInfo", "EspIdfSigningKeyInfo")
load(":toolsets.bzl", "esp_idf_bind_sdk")

def _esp_idf_manifest_inputs(declarations):
    paths = {item["path"]: True for item in declarations.manifests.values()}
    return [file for file in declarations.files.to_list() if file.path in paths]

def _esp_idf_config_impl(ctx):
    chip = ctx.attr._chip[EspIdfChipSettingInfo].value
    if not chip:
        fail("Config requires an explicit chip context: depend on it from esp_idf_image(chip = ...) or use --@rules_esp_idf//:chip=<chip>")
    sdk = esp_idf_bind_sdk(ctx, ctx.attr.sdk[EspIdfSdkSourceInfo], chip)
    signing_key = ctx.attr.signing_key[EspIdfSigningKeyInfo] if getattr(ctx.attr, "signing_key", None) else None
    if signing_key and (signing_key.sdk_identity != sdk.identity or signing_key.release != sdk.release):
        fail("Native signing key must use the config SDK")
    public_inputs = [signing_key.public_key] if signing_key and signing_key.version == 1 else []
    if bool(ctx.attr.tee_partition_table) != (ctx.attr.tee_mode == "secure"):
        fail("tee_partition_table is required exactly for tee_mode = secure")
    if not ctx.attr.tee_mode and (ctx.attr.tee_service_yaml or ctx.attr.tee_services or ctx.attr.tee_deps):
        fail("TEE services require an explicit tee_mode")
    public_inputs += ctx.files.tee_partition_table + ctx.files.tee_service_yaml
    description = ctx.attr.project[EspIdfProjectInfo]
    base = description.declarations
    nodes, manifests, imports = dict(base.nodes), dict(base.manifests), dict(base.imports)
    files, selected_roots = [base.files], list(base.roots)
    for target in ctx.attr.tee_deps:
        item = target[EspIdfDeclarationInfo]
        esp_idf_merge_declarations(nodes, item.nodes)
        esp_idf_merge_declarations(manifests, item.manifests)
        esp_idf_merge_declarations(imports, item.imports)
        files.append(item.files)
        selected_roots += item.roots
    declarations = struct(nodes = nodes, manifests = manifests, imports = imports, roots = selected_roots, files = depset(transitive = files))
    nodes, manifests, imports = declarations.nodes, declarations.manifests, dict(declarations.imports)
    for target in ctx.attr.tee_services:
        item = target[EspIdfImportInfo]
        imports[str(target.label)] = item
    for node in nodes.values():
        if node.get("sdk") and node["sdk"] != sdk.identity:
            fail("SDK component belongs to a different SDK: " + node["sdk"])
    roots = list(description.kconfig_roots)
    for node in nodes.values():
        for field, role in [("kconfigs", "component"), ("project_kconfigs", "project")]:
            roots += [struct(file = file, role = role) for file in node.get(field, [])]
    unique = {}
    for item in roots:
        if item.file.path in unique and unique[item.file.path].role != item.role:
            fail("Kconfig has conflicting component/project roles: " + item.file.path)
        unique[item.file.path] = item
    roots = [unique[key] for key in sorted(unique)]
    kconfig_inputs = depset([item.file for item in roots] + description.kconfig_inputs + [file for node in nodes.values() for file in node.get("kconfig_inputs", [])]).to_list()
    catalogs = {item["sources"].catalog.path: item["sources"] for item in manifests.values() if item.get("sources")}
    for item in catalogs.values():
        if item.release != sdk.release or item.runtime_key != sdk.import_key:
            fail("Component catalog must use the config SDK release and Python snapshot")
    project = None
    if description.root:
        project = struct(root = description.root, files = description.files, cmake_target = description.cmake_target)
    cmake_resources = esp_idf_cmake_resources(description.label, description.cmake_inputs, project = project)
    model = ctx.actions.declare_file("_esp_idf_internal/" + ctx.label.name + "/model.json")
    directory = ctx.actions.declare_directory("_esp_idf_internal/" + ctx.label.name + "/configuration")
    config = EspIdfConfigInfo(sdk = sdk, model = model, directory = directory, files = depset([model, directory]), declarations = declarations, imports = imports, chip = chip, project = project, catalogs = catalogs, cmake_resources = cmake_resources, kconfig_inputs = kconfig_inputs, kconfig_roots = roots, native_publication = ctx.actions.declare_directory("_esp_idf_internal/" + ctx.label.name + "/native_publication"), file_timestamp = getattr(ctx.attr, "file_timestamp", -1), signing_key = signing_key, public_inputs = public_inputs)
    if any([file.is_directory for file in ctx.files.defaults]):
        fail("defaults requires regular Files, not config targets or directory artifacts")
    defaults = [file.path for file in ctx.files.defaults]
    source_inputs = [depset(cmake_resources.keys() + public_inputs), sdk.files] + [item.files for item in imports.values()] + [item.files for item in catalogs.values()] + ([project.files] if project else [])
    projected = esp_idf_configuration_declarations(nodes, declarations.roots)
    manifest_records = {key: {field: value for field, value in item.items() if field != "sources"} for key, item in manifests.items()}
    values = dict(chip = chip, build_system = ctx.attr.build_system, project = dict(root = project.root.dirname, cmake_target = project.cmake_target) if project else None, project_name = description.project_name, project_version = description.project_version, project_scope = description.project_scope, project_directory = description.directory, defaults = defaults, kconfigs = [item.file.path for item in roots if item.role == "component"], project_kconfigs = [item.file.path for item in roots if item.role == "project"], cmake_resources = {file.path: dict(path = item.path, label = item.label) for file, item in cmake_resources.items()}, imports = {key: dict(name = item.name, identity = item.identity or item.name, root = item.root.dirname) for key, item in imports.items()}, declarations = dict(nodes = projected.nodes, roots = projected.roots, manifests = manifest_records), catalogs = [item.catalog.path for item in catalogs.values()], model = model.path, directory = directory.path)
    if ctx.attr.tee_mode:
        values["tee"] = dict(mode = ctx.attr.tee_mode, partition_table = ctx.file.tee_partition_table.path if ctx.file.tee_partition_table else None, service_yaml = [file.path for file in ctx.files.tee_service_yaml], service_components = [target[EspIdfImportInfo].name for target in ctx.attr.tee_services])
    if signing_key:
        values["signing"] = dict(logical_name = signing_key.logical_name, version = signing_key.version, public_key = signing_key.public_key.path if signing_key.version == 1 else None)
    values["kconfig_directories"] = sorted({file.path if file.is_directory else file.dirname: True for file in kconfig_inputs}.keys())
    values["source_files"] = [file.path for file in depset(kconfig_inputs, transitive = source_inputs).to_list()]
    values["source_directories"] = [file.path for file in depset(kconfig_inputs, transitive = source_inputs).to_list() if file.is_directory]
    inputs = ctx.files.defaults + kconfig_inputs + cmake_resources.keys() + _esp_idf_manifest_inputs(declarations)
    esp_idf_build_action(ctx, config, "configure", values, inputs + depset(transitive = source_inputs).to_list(), [model, directory], "EspIdfConfigure")
    esp_idf_publication_generators(ctx, config)
    table = esp_idf_layout_action(ctx, config)
    return [config, table, DefaultInfo(files = config.files), OutputGroupInfo(esp_idf_partition_table = depset([table.binary]), esp_idf_deployment_partition_table = depset([table.deployment_binary]), esp_idf_signature_evidence = depset([table.security.evidence] + table.security.public_keys if table.security else []), esp_idf_layout_evidence = depset([table.descriptor]), esp_idf_native_publication = depset([config.native_publication]))]

esp_idf_config = rule(implementation = _esp_idf_config_impl, attrs = {
    "tee_mode": attr.string(values = ["", "application", "secure"], doc = "Explicit ESP-TEE application binding or independent SDK secure subproject."),
    "tee_partition_table": attr.label(allow_single_file = True, doc = "Explicit generated partition-table File for the independent secure TEE configuration."),
    "tee_service_yaml": attr.label_list(allow_files = True, doc = "Declared custom secure-service interface YAML files."),
    "tee_deps": attr.label_list(providers = [EspIdfDeclarationInfo], doc = "Explicit native/catalog dependencies of the independently selected TEE project."),
    "tee_services": attr.label_list(providers = [EspIdfImportInfo], doc = "Explicit imports of custom secure-service components."),
    "sdk": attr.label(mandatory = True, providers = [EspIdfSdkSourceInfo]),
    "project": attr.label(mandatory = True, providers = [EspIdfProjectInfo]),
    "build_system": attr.string(mandatory = True, values = ["v1", "v2"]),
    "defaults": attr.label_list(allow_files = True),
    "signing_key": attr.label(providers = [EspIdfSigningKeyInfo], doc = "Explicit binding for native SDK signing metadata. Only an SDK-required V1 public verification File enters Configure."),
    # Unix seconds are explicit content metadata; -1 means no metadata binding.
    "file_timestamp": attr.int(default = -1, doc = "Explicit UTC Unix timestamp for FATFS PRESERVE_TIME inputs. Negative means undeclared; host ctime is never used for this mode. This affects data producers only."),
    "_chip": attr.label(default = "//:chip", providers = [EspIdfChipSettingInfo]),
}, toolchains = [ESP_IDF_EXECUTION_TYPE])
