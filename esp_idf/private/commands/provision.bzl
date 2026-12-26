"""SDK-local V1 operator; package paths and ports are runtime inputs."""

load("//esp_idf/private/rules:providers.bzl", "EspIdfFlashRuntimeInfo", "EspIdfSdkSourceInfo")
load(":common.bzl", "esp_idf_command_environment", "esp_idf_command_executable", "esp_idf_command_runfile")

def _esp_idf_provision_v1_impl(ctx):
    sdk = ctx.attr.sdk[EspIdfSdkSourceInfo]
    runtime = ctx.attr.runtime[EspIdfFlashRuntimeInfo]
    if sdk.release != runtime.release:
        fail("SDK provisioning runtime belongs to another SDK release")

    # Origin: the SDK-local binding protocol in runtime/provision_command.py.
    # Rationale: freeze runtime provenance without package/device buildsettings.
    binding = ctx.actions.declare_file(ctx.label.name + ".json")
    ctx.actions.write(binding, json.encode(dict(schema = 1, sdk_identity = sdk.identity, release = runtime.release, python_metadata = runtime.python_metadata, lock_runfile = runtime.lock_runfile, python_version = runtime.python_version)))
    launcher = esp_idf_command_executable(ctx, runtime)
    files = [binding] + launcher.outputs
    return [
        DefaultInfo(files = depset(files), executable = launcher.executable, runfiles = ctx.runfiles(files = files).merge(runtime.runfiles)),
        esp_idf_command_environment(runtime, {"RULES_ESP_IDF_PROVISION_BINDING": esp_idf_command_runfile(ctx, binding)}),
    ]

esp_idf_provision_v1_command = rule(
    doc = "Use a previously checked V1 package with explicit runtime package/port selection; no image dependencies.",
    implementation = _esp_idf_provision_v1_impl,
    executable = True,
    attrs = {
        "sdk": attr.label(mandatory = True, providers = [EspIdfSdkSourceInfo]),
        "runtime": attr.label(mandatory = True, providers = [EspIdfFlashRuntimeInfo]),
    },
)
