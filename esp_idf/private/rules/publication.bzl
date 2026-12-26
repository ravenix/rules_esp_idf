"""Checked named partition bindings and deterministic flash packages."""

load("//esp_idf/private/commands:settings.bzl", "esp_idf_package_transition")
load("//esp_idf/toolchains:execution.bzl", "ESP_IDF_EXECUTION_TYPE")
load(":actions.bzl", "esp_idf_build_action")
load(":partition_tables.bzl", "esp_idf_layout_compatibility_action")
load(":providers.bzl", "EspIdfConfigInfo", "EspIdfImageInfo", "EspIdfPackageInfo", "EspIdfPartitionInfo", "EspIdfPartitionTableInfo", "EspIdfSecurityInfo", "EspIdfSigningKeyInfo")
load(":security.bzl", "esp_idf_signing_actions")

def _esp_idf_relative_path(path):
    if not path or path.startswith("/") or "\\" in path or any([part in ["", ".", ".."] for part in path.split("/")]) or ":" in path:
        fail("Package paths must be nonempty relative paths without traversal: " + path)
    return path

def _esp_idf_publication_action(ctx, config, operation, values, inputs, outputs, mnemonic):
    esp_idf_build_action(ctx, config, "publication", dict(values, operation = operation), inputs, outputs, mnemonic)

def _esp_idf_partition_impl(ctx):
    if bool(ctx.attr.image) == bool(ctx.attr.src):
        fail("Partition requires exactly one of image or src")
    layout = ctx.attr.layout or ctx.attr.image
    if not layout:
        fail("Raw partition data requires an explicit layout image")
    table = layout[EspIdfPartitionTableInfo]
    config = ctx.attr.image[EspIdfConfigInfo] if ctx.attr.image else table.config
    if config.sdk.identity != table.config.sdk.identity or config.chip != table.config.chip:
        fail("Image and partition table must use the same SDK and chip")
    image = ctx.attr.image[EspIdfImageInfo] if ctx.attr.image else None
    if image and (ctx.attr.signing_keys or ctx.attr.skip_padding):
        fail("Image signing belongs to esp_idf_image, not its placement")
    model = config.model if image else None
    source = ctx.attr.image or ctx.attr.src
    reused = source[EspIdfPartitionInfo] if not image and EspIdfPartitionInfo in source else None
    if reused and (reused.model != None or reused.elf != None):
        fail("An executable partition cannot supply raw data")
    if reused and (reused.config.sdk.identity != config.sdk.identity or reused.config.chip != config.chip):
        fail("Reused data and selected layout must use the same SDK and chip")
    binary = image.binary if image else reused.binary if reused else ctx.file.src
    security = getattr(reused, "security", None) if reused else source[EspIdfSecurityInfo] if EspIdfSecurityInfo in source else None
    if ctx.attr.signing_keys:
        if security:
            fail("Artifact is already signed; reuse it without signing options")
        security = esp_idf_signing_actions(ctx, config, binary, "data", [target[EspIdfSigningKeyInfo] for target in ctx.attr.signing_keys], ctx.attr.skip_padding)
        binary = security.binary
    elif ctx.attr.skip_padding:
        fail("skip_padding requires an explicit V2 data signing selection")
    elf, mapfile = (image.elf, image.map) if image else (None, None)
    name = _esp_idf_relative_path(ctx.label.name)
    validation = ctx.actions.declare_file("_esp_idf_internal/" + ctx.label.name + "/validation.json")
    compatibility = esp_idf_layout_compatibility_action(ctx, config, table) if image and config.model != table.config.model else None
    values = dict(table = table.descriptor.path, binary = binary.path, validation = validation.path, model = model.path if model else None, partition = ctx.attr.partition, name = name, table_binary = table.binary.path, table_model = table.config.model.path, sdk_identity = config.sdk.identity, release = config.sdk.release, compatibility = compatibility.evidence.path if compatibility else None, native = compatibility.native.path if compatibility else None)
    inputs = [table.descriptor, table.binary, binary] + ([model] if model else []) + (compatibility.files.to_list() if compatibility else [])
    if security:
        if security.binary != binary or security.kind != ("image" if image else "data"):
            fail("Signed artifact does not match the selected partition input")
        values["security"] = dict(evidence = security.evidence.path, public_key = security.public_key.path, public_keys = [file.path for file in security.public_keys])
        inputs += [security.evidence] + security.public_keys
    _esp_idf_publication_action(ctx, config, "partition", values, inputs, [validation], "EspIdfPartition")
    groups = dict(esp_idf_layout_evidence = depset([compatibility.evidence if compatibility else table.descriptor]), esp_idf_signature_evidence = depset([security.evidence] + security.public_keys if security else []))
    if not image:
        groups["esp_idf_binary"] = depset([binary])
    return [DefaultInfo(files = depset([validation])), OutputGroupInfo(**groups), EspIdfPartitionInfo(config = config, table = table, compatibility = compatibility, binary = binary, validation = validation, model = model, elf = elf, map = mapfile, name = name, partition = ctx.attr.partition, security = security)] + ([security] if security and not image else [])

esp_idf_partition = rule(implementation = _esp_idf_partition_impl, attrs = {
    "image": attr.label(providers = [EspIdfImageInfo, EspIdfConfigInfo]),
    "src": attr.label(allow_single_file = True),
    "layout": attr.label(providers = [EspIdfImageInfo, EspIdfPartitionTableInfo]),
    "partition": attr.string(mandatory = True),
    "signing_keys": attr.label_list(providers = [EspIdfSigningKeyInfo], doc = "Explicit local-key bindings for a raw data payload; typed data reuse retains its original signature owner."),
    "skip_padding": attr.bool(doc = "Explicit SDK V2 raw-data signature mode; never applies to executable images."),
}, toolchains = [ESP_IDF_EXECUTION_TYPE])

def _esp_idf_target_label(target):
    return str(target.label)

def _esp_idf_package_impl(ctx):
    if not ctx.attr.partitions:
        fail("Package requires at least one checked partition")
    targets = sorted(ctx.attr.partitions, key = _esp_idf_target_label)
    first = targets[0][EspIdfPartitionInfo]
    config, table = first.config, first.table
    directory = _esp_idf_relative_path(ctx.attr.output_dir or ctx.label.name)
    table_output = ctx.actions.declare_file(directory + "/partition_table.bin")
    deployment = getattr(table, "deployment_binary", table.binary)
    table_security = getattr(table, "security", None)
    ctx.actions.symlink(output = table_output, target_file = deployment)
    inputs, outputs, partitions, paths = [table.descriptor, table.binary, deployment], [table_output], [], {"flasher_args.json": True, "partition_table.bin": True}
    if table_security:
        inputs += [table_security.evidence] + table_security.public_keys
    native_sources = {}
    trusted = []
    for target in ctx.attr.trusted_signing_keys:
        key = target[EspIdfSigningKeyInfo]
        if key.sdk_identity != config.sdk.identity or key.release != config.sdk.release:
            fail("Package trust key belongs to a different SDK")
        trusted.append(dict(public_key = key.public_key.path, version = key.version))
        inputs.append(key.public_key)
    for target in targets:
        binding = target[EspIdfPartitionInfo]
        own, own_table = binding.config, binding.table
        if own.sdk.identity != config.sdk.identity or own.chip != config.chip:
            fail("Package partitions must use the same SDK and chip")
        publications = [(binding.binary, binding.name + ".bin")]
        if binding.elf:
            publications += [(binding.elf, binding.name + ".elf"), (binding.map, binding.name + ".map")]
        for source, filename in publications:
            if filename in paths or filename == "native" or filename.startswith("native/"):
                fail("Duplicate or reserved package filename: " + filename)
            paths[filename] = True
            output = ctx.actions.declare_file(directory + "/" + filename)
            ctx.actions.symlink(output = output, target_file = source)
            outputs.append(output)
        for contributor in [own, own_table.config]:
            native_sources[contributor.native_publication.path] = dict(directory = contributor.native_publication.path, table = own_table.descriptor.path, table_binary = own_table.binary.path)
            inputs.append(contributor.native_publication)
        inputs += [binding.binary, binding.validation, own_table.descriptor, own_table.binary] + ([binding.model] if binding.model else []) + (binding.compatibility.files.to_list() if binding.compatibility else [])
        partition_values = dict(binary = binding.binary.path, validation = binding.validation.path, model = binding.model.path if binding.model else None, name = binding.name, partition = binding.partition, table = own_table.descriptor.path, table_binary = own_table.binary.path, table_model = own_table.config.model.path, sdk_identity = own.sdk.identity, release = own.sdk.release, compatibility = binding.compatibility.evidence.path if binding.compatibility else None, native = binding.compatibility.native.path if binding.compatibility else None)
        security = getattr(binding, "security", None)
        if security:
            partition_values["security"] = dict(evidence = security.evidence.path, public_key = security.public_key.path, public_keys = [file.path for file in security.public_keys])
            inputs += [security.evidence] + security.public_keys
        elif ctx.attr.purpose == "secure_boot_v1_bootstrap" and binding.model:
            native_key = getattr(own, "signing_key", None)
            if native_key and native_key.version == 1:
                partition_values["native_public_key"] = native_key.public_key.path
                inputs.append(native_key.public_key)
        partitions.append(partition_values)
    native_output = ctx.actions.declare_directory(directory + "/native")
    outputs.append(native_output)
    flasher = ctx.actions.declare_file(directory + "/flasher_args.json")
    _esp_idf_publication_action(ctx, config, "package", dict(table = table.descriptor.path, table_binary = table.binary.path, deployment_table = deployment.path, table_security = dict(evidence = table_security.evidence.path, public_key = table_security.public_key.path) if table_security else None, trusted_keys = trusted, purpose = ctx.attr.purpose, python_metadata = config.sdk.python_metadata, table_name = "partition_table", partitions = partitions, native_sources = [native_sources[key] for key in sorted(native_sources)], native_output = native_output.path, output = flasher.path), inputs, [flasher, native_output], "EspIdfPackage")
    files = depset(outputs + [flasher])
    return [DefaultInfo(files = files, runfiles = ctx.runfiles(transitive_files = files)), EspIdfPackageInfo(files = files, flasher_args = flasher, sdk_identity = config.sdk.identity, release = config.sdk.release, python_metadata = config.sdk.python_metadata, purpose = ctx.attr.purpose)]

esp_idf_package = rule(implementation = _esp_idf_package_impl, cfg = esp_idf_package_transition, attrs = {
    "_allowlist_function_transition": attr.label(default = "@bazel_tools//tools/allowlists/function_transition_allowlist"),
    "partitions": attr.label_list(mandatory = True, providers = [EspIdfPartitionInfo]),
    "output_dir": attr.string(),
    "trusted_signing_keys": attr.label_list(providers = [EspIdfSigningKeyInfo], doc = "Explicit SDK/chip-compatible executable/table trust roots. Empty retains strict single-key publication; private keys never enter packaging."),
    "purpose": attr.string(default = "deployment", values = ["deployment", "secure_boot_v1_bootstrap", "secure_boot_v1_update"], doc = "Explicit publication purpose; one-time V1 bootstrap requires the separate local provisioning operator."),
}, toolchains = [ESP_IDF_EXECUTION_TYPE])
