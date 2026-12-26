"""Native partition tables and independent cross-configuration layout checks."""

load(":actions.bzl", "esp_idf_build_action")
load(":generators.bzl", "esp_idf_generator_actions")
load(":providers.bzl", "EspIdfPartitionTableInfo")
load(":security.bzl", "esp_idf_table_signing_actions")

def _esp_idf_layout_inputs(ctx, configuration):
    native = ctx.actions.declare_directory("_esp_idf_internal/" + ctx.label.name + "/native_layout")
    sources = depset(configuration.cmake_resources.keys(), transitive = [configuration.sdk.files] + [item.files for item in configuration.imports.values()] + [item.files for item in configuration.catalogs.values()] + ([configuration.project.files] if configuration.project else []))
    esp_idf_generator_actions(ctx, configuration, sources, {}, [], native, stage = "layout")
    values = dict(native = native.path, model = configuration.model.path, directory = configuration.directory.path, sdk_identity = configuration.sdk.identity, release = configuration.sdk.release)
    return native, values, [native] + configuration.files.to_list() + sources.to_list()

def esp_idf_layout_action(ctx, configuration):
    """Publish a table from the configuration's actual native producer.

    Args:
        ctx: Table action owner.
        configuration: SDK/chip-bound config and complete native input bindings.

    Returns:
        Typed native table descriptor and binary with their owning config.
    """
    prefix = "_esp_idf_internal/" + ctx.label.name
    descriptor = ctx.actions.declare_file(prefix + "/partition_table.json")
    binary = ctx.actions.declare_file(ctx.label.name + "/partition_table.bin")
    _, values, inputs = _esp_idf_layout_inputs(ctx, configuration)
    values.update(operation = "table", output = descriptor.path, binary_output = binary.path)
    esp_idf_build_action(ctx, configuration, "publication", values, inputs, [descriptor, binary], "EspIdfPartitionTable")
    key = getattr(configuration, "signing_key", None)
    security = esp_idf_table_signing_actions(ctx, configuration, binary, key) if key and key.version == 1 else None
    return EspIdfPartitionTableInfo(config = configuration, descriptor = descriptor, binary = binary, deployment_binary = security.binary if security else binary, security = security)

def esp_idf_layout_compatibility_action(ctx, configuration, table):
    """Check another configuration against an explicitly selected native table.

    Args:
        ctx: Checked-partition action owner.
        configuration: Image config, including its own explicit resources.
        table: Explicitly selected native table.

    Returns:
        Evidence and native inputs needed to revalidate placement and packages.
    """
    evidence = ctx.actions.declare_file("_esp_idf_internal/" + ctx.label.name + "/layout_compatibility.json")
    native, values, inputs = _esp_idf_layout_inputs(ctx, configuration)
    values.update(operation = "layout_compatibility", table = table.descriptor.path, table_binary = table.binary.path, output = evidence.path)
    esp_idf_build_action(ctx, configuration, "publication", values, inputs + [table.descriptor, table.binary], [evidence], "EspIdfLayoutCompatibility")
    return struct(evidence = evidence, native = native, files = depset([evidence, native] + configuration.cmake_resources.keys()))
