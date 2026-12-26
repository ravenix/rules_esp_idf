"""Independent SDK-backed signature actions and verified artifact declarations."""

load("//esp_idf/toolchains:execution.bzl", "ESP_IDF_EXECUTION_TYPE")
load(":execution_policy.bzl", "ESP_IDF_IMAGE_EXECUTION_REQUIREMENTS")
load(":providers.bzl", "EspIdfSdkSourceInfo", "EspIdfSecurityInfo", "EspIdfSigningKeyInfo")

def _esp_idf_security_action(ctx, config, operation, values, inputs, outputs, mnemonic, namespace = ""):
    execution = ctx.toolchains[ESP_IDF_EXECUTION_TYPE]
    runtime = getattr(execution, "security_runtimes", {}).get(config.sdk.runtime_key)
    if not runtime:
        fail("Selected SDK execution runtime has no security artifact capability")
    request = ctx.actions.declare_file("_esp_idf_internal/" + ctx.label.name + "/security/" + namespace + operation + ".json")
    ctx.actions.write(request, json.encode(values))
    ctx.actions.run(
        executable = runtime.executable,
        arguments = runtime.arguments + [operation, request.path],
        inputs = depset([request] + inputs, transitive = [runtime.files]),
        outputs = outputs,
        mnemonic = mnemonic,
        progress_message = "ESP-IDF " + operation + " %{label}",
        toolchain = ESP_IDF_EXECUTION_TYPE,
        execution_requirements = ESP_IDF_IMAGE_EXECUTION_REQUIREMENTS,
        env = {"PYTHONHASHSEED": "0", "SOURCE_DATE_EPOCH": "0", "LC_ALL": "C", "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1"},
    )

def esp_idf_signing_actions(ctx, config, source, kind, bindings, skip_padding = False, output = None, namespace = ""):
    """Register independently cached security stages for one artifact owner.

    Only the sign action and explicit key extraction receive private Files.
    The returned provider selects the verified BIN, not the unverified output.

    Args:
        ctx: Artifact owner's rule context and selected execution toolchain.
        config: Explicit SDK/chip context, with native model when required.
        source: Original unsigned artifact File.
        kind: SDK security operation category: image, data or table.
        bindings: Ordered, explicit local signing-key providers.
        skip_padding: Explicit SDK V2 raw-data padding selection.
        output: Optional predeclared verified output File.
        namespace: Owner-local prefix for independent security intermediates.

    Returns:
        EspIdfSecurityInfo selecting the verified BIN and public evidence.
    """
    if not bindings:
        fail("Signing requires an explicit local key binding")
    binding = bindings[0]
    key = binding.key
    for selected in bindings:
        if selected.sdk_identity != config.sdk.identity or selected.release != config.sdk.release:
            fail("Signing key binding belongs to a different SDK")
        if selected.version != binding.version:
            fail("All artifact signing keys must use the same signature version")
    if len({item.key: True for item in bindings}) != len(bindings):
        fail("Duplicate artifact signing key")
    configured_key = getattr(config, "signing_key", None)
    if kind == "image" and configured_key and configured_key.key != key:
        fail("Signature key and native configuration key binding differ")
    prefix = "_esp_idf_internal/" + ctx.label.name + "/security/" + namespace
    recipe = ctx.actions.declare_file(prefix + "recipe.json")
    values = dict(kind = kind, sdk_identity = config.sdk.identity, release = config.sdk.release, chip = config.chip, output = recipe.path)
    inputs = []
    if kind in ["image", "table"] or len(bindings) > 1:
        values["model"] = config.model.path
        inputs.append(config.model)
    if kind == "data":
        values.update(version = binding.version, skip_padding = skip_padding)
    if len(bindings) > 1:
        values["signer_count"] = len(bindings)
    if binding.version != None:
        values["binding_version"] = binding.version
    _esp_idf_security_action(ctx, config, "plan", values, inputs, [recipe], "EspIdfSecurityPlan", namespace)
    signed, public_keys = source, []
    for index, selected in enumerate(bindings):
        part = "signer_" + str(index) + "/" if index else ""
        signed_output = ctx.actions.declare_file(prefix + part + "signed.bin")
        public_key = ctx.actions.declare_file(prefix + part + "public_key.bin")
        values = dict(recipe = recipe.path, source = signed.path, key = selected.key.path, output = signed_output.path, public_key = public_key.path)
        if index:
            values["append"] = True
        _esp_idf_security_action(ctx, config, "sign", values, [recipe, signed, selected.key], [signed_output, public_key], "EspIdfSign", namespace + part)
        signed = signed_output
        public_keys.append(public_key)
    public_key = public_keys[0]
    binary = output or ctx.actions.declare_file(ctx.label.name + "/signed/" + ctx.label.name.rsplit("/", 1)[-1] + ".bin")
    evidence = ctx.actions.declare_file(prefix + "verification.json")
    values = dict(recipe = recipe.path, source = source.path, signed = signed.path, public_key = public_key.path, output = binary.path, evidence = evidence.path)
    if len(public_keys) > 1:
        values["public_keys"] = [file.path for file in public_keys]
    _esp_idf_security_action(ctx, config, "verify", values, [recipe, source, signed] + public_keys, [binary, evidence], "EspIdfVerifySignature", namespace)
    return EspIdfSecurityInfo(binary = binary, evidence = evidence, public_key = public_key, public_keys = public_keys, kind = kind)

# buildifier: disable=unused-variable
def _esp_idf_table_sign_expansion(template_ctx, *, input_directories, output_directories, tools, additional_inputs, additional_params):
    routes = input_directories["routing"]
    if len(routes.children) != 1 or routes.children[0].basename not in ["sign", "unsigned"]:
        fail("Invalid native table signing selection")
    selected = [file for file in routes.children if file.basename == "sign"]
    if not selected:
        return
    signed = template_ctx.declare_file("signed.bin", directory = output_directories["signed"])
    public = template_ctx.declare_file("public_key.bin", directory = output_directories["signed"])
    template_ctx.run(
        executable = tools["python"],
        arguments = json.decode(additional_params["arguments"]) + ["table-sign", additional_inputs["recipe"].path, additional_inputs["source"].path, additional_inputs["key"].path, signed.path, public.path],
        inputs = [additional_inputs["recipe"], additional_inputs["source"], additional_inputs["key"]],
        tools = [tools["runtime"]],
        outputs = [signed, public],
        progress_message = "ESP-IDF table signing " + additional_params["label"],
    )

def esp_idf_table_signing_actions(ctx, config, source, binding):
    """Select required table signing after native policy, without unsigned key inputs.

    Args:
        ctx: Configuration owner's rule context and execution toolchain.
        config: Explicit SDK/chip context and resolved native policy model.
        source: Unsigned semantic partition-table File.
        binding: Explicit local key provider; only signing children bind its key.

    Returns:
        EspIdfSecurityInfo selecting the verified deployment table and evidence.
    """
    prefix = "_esp_idf_internal/" + ctx.label.name + "/security/table/"
    recipe = ctx.actions.declare_file(prefix + "recipe.json")
    routing = ctx.actions.declare_directory(prefix + "routing")
    signed = ctx.actions.declare_directory(prefix + "signed")
    binary = ctx.actions.declare_file(ctx.label.name + "/signed/" + ctx.label.name.rsplit("/", 1)[-1] + ".bin")
    public = ctx.actions.declare_file(prefix + "public_key.bin")
    evidence = ctx.actions.declare_file(prefix + "verification.json")
    _esp_idf_security_action(ctx, config, "plan", dict(kind = "table", model = config.model.path, binding_version = binding.version, sdk_identity = config.sdk.identity, release = config.sdk.release, chip = config.chip, output = recipe.path, routing = routing.path), [config.model], [recipe, routing], "EspIdfSecurityPlan", "table/")
    runtime = ctx.toolchains[ESP_IDF_EXECUTION_TYPE].security_runtimes[config.sdk.runtime_key]
    ctx.actions.map_directory(
        input_directories = {"routing": routing},
        output_directories = {"signed": signed},
        additional_inputs = {"recipe": recipe, "source": source, "key": binding.key},
        tools = {"python": runtime.executable, "runtime": runtime.files},
        additional_params = {"arguments": json.encode(runtime.arguments), "label": str(ctx.label)},
        implementation = _esp_idf_table_sign_expansion,
        mnemonic = "EspIdfSign",
        toolchain = ESP_IDF_EXECUTION_TYPE,
        execution_requirements = ESP_IDF_IMAGE_EXECUTION_REQUIREMENTS,
        env = {"PYTHONHASHSEED": "0", "SOURCE_DATE_EPOCH": "0", "LC_ALL": "C", "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1"},
    )
    _esp_idf_security_action(ctx, config, "verify-table", dict(recipe = recipe.path, source = source.path, signed_directory = signed.path, public_key = public.path, output = binary.path, evidence = evidence.path), [recipe, source, signed], [binary, public, evidence], "EspIdfVerifySignature", "table/")
    return EspIdfSecurityInfo(binary = binary, evidence = evidence, public_key = public, public_keys = [public], kind = "table")

def _esp_idf_signing_key_impl(ctx):
    source = ctx.attr.sdk[EspIdfSdkSourceInfo]
    logical = ctx.attr.logical_name
    if not logical or logical.startswith("/") or "\\" in logical or ":" in logical or any([part in ["", ".", ".."] for part in logical.split("/")]):
        fail("Signing key logical_name must be an explicit relative project path")
    public_key = ctx.actions.declare_file(ctx.label.name + "/public_key.bin")
    binding = struct(sdk = struct(runtime_key = source.identity))
    _esp_idf_security_action(ctx, binding, "extract", dict(version = ctx.attr.version, key = ctx.file.key.path, output = public_key.path), [ctx.file.key], [public_key], "EspIdfExtractPublicKey")
    return [DefaultInfo(files = depset([public_key])), EspIdfSigningKeyInfo(key = ctx.file.key, public_key = public_key, sdk_identity = source.identity, release = source.release, version = ctx.attr.version, logical_name = logical)]

esp_idf_signing_key = rule(
    implementation = _esp_idf_signing_key_impl,
    doc = "Bind an explicit private key to an SDK, signature version and native project-relative key name. Only its derived public key is a default output.",
    attrs = {
        "sdk": attr.label(mandatory = True, providers = [EspIdfSdkSourceInfo]),
        "key": attr.label(mandatory = True, allow_single_file = True),
        "version": attr.int(mandatory = True, values = [1, 2]),
        "logical_name": attr.string(mandatory = True),
    },
    toolchains = [ESP_IDF_EXECUTION_TYPE],
)
