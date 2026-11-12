"""Shared declared-input BUILD action registration."""

load("//esp_idf/toolchains:execution.bzl", "ESP_IDF_EXECUTION_TYPE")
load(":execution_policy.bzl", "ESP_IDF_IMAGE_EXECUTION_REQUIREMENTS")

def esp_idf_build_action(ctx, config, operation, values, inputs, outputs, mnemonic):
    """Register one network-free stage with complete execution tools and runtime.

    Args:
        ctx: Action-owning rule context.
        config: SDK/chip-bound configuration provider.
        operation: Backend operation suffix.
        values: Canonical operation request fields.
        inputs: Complete stage-specific input Files.
        outputs: Nonempty declared outputs; first File identifies its internal request.
        mnemonic: Bazel action mnemonic.
    """
    if not outputs:
        fail("ESP-IDF build action requires a primary output")
    selected = ctx.toolchains[ESP_IDF_EXECUTION_TYPE]
    sdk = config.sdk
    if sdk.runtime_key not in selected.runtimes or selected.host not in sdk.tools:
        fail("SDK has no matching compiler/CMake/Python runtime for execution host " + selected.host)
    runtime = selected.runtimes[sdk.runtime_key]
    if not hasattr(runtime, "executable"):
        fail("BUILD-owned configuration requires a hermetic Python action runtime")
    tools = sdk.tools[selected.host]
    primary = outputs[0].path.split("/bin/", 1)[-1]
    request = ctx.actions.declare_file("_esp_idf_internal/" + ctx.label.name + "/requests/" + operation + "/" + primary + ".json")
    values = dict(values, requirements = runtime.lock.path, sdk = sdk.root.dirname, compiler = tools.compiler.path, cmake = tools.cmake.path, ninja = tools.ninja.path, tool_environment = tools.environment)
    ctx.actions.write(request, json.encode(values))
    ctx.actions.run(execution_requirements = ESP_IDF_IMAGE_EXECUTION_REQUIREMENTS, executable = runtime.executable, arguments = runtime.arguments + ["esp_idf_build_" + operation, request.path], inputs = depset([request] + inputs, transitive = [runtime.files, tools.files]), outputs = outputs, mnemonic = mnemonic, progress_message = "ESP-IDF " + operation + " %{label}", toolchain = ESP_IDF_EXECUTION_TYPE, env = {"PYTHONHASHSEED": "0", "SOURCE_DATE_EPOCH": "0", "LC_ALL": "C", "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1"})
