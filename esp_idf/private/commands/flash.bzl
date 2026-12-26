"""Flash a prepared package using its SDK-owned local operator executable."""

load("//esp_idf/private/rules:providers.bzl", "EspIdfFlashRuntimeInfo", "EspIdfPackageInfo", "EspIdfSdkSourceInfo")
load(":common.bzl", "esp_idf_command_environment", "esp_idf_command_executable", "esp_idf_command_runfile")
load(":settings.bzl", "EspIdfCommandPortInfo")

def _esp_idf_flash_command_impl(ctx):
    if EspIdfPackageInfo not in ctx.attr.package:
        fail("Select an esp_idf_package with --@rules_esp_idf//tools:package=//path:package")
    port = ctx.attr.port[EspIdfCommandPortInfo].value
    if not port.strip():
        fail("Select a serial port with --@rules_esp_idf//tools:port=<port>")
    package = ctx.attr.package[EspIdfPackageInfo]
    if getattr(package, "purpose", "deployment") == "secure_boot_v1_bootstrap":
        fail("One-time V1 bootstrap requires the dedicated provision-v1 command and a bootstrap package")
    sdk = ctx.attr.sdk[EspIdfSdkSourceInfo]
    runtime = ctx.attr.runtime[EspIdfFlashRuntimeInfo]
    if sdk.identity != package.sdk_identity:
        fail("Flash SDK and package belong to different SDKs")
    if sdk.release != runtime.release:
        fail("SDK command runtime belongs to another SDK release")
    if package.flasher_args == None:
        fail("Flash command requires a prepared package with flash metadata and an SDK operator runtime")
    if runtime.release != package.release or runtime.python_metadata != package.python_metadata:
        fail("Flash package and operator runtime belong to another SDK release or Python snapshot")
    binding = ctx.actions.declare_file(ctx.label.name + ".json")
    ctx.actions.write(binding, json.encode({
        "schema": 1,
        "manifest": esp_idf_command_runfile(ctx, package.flasher_args),
        "lock_runfile": runtime.lock_runfile,
        "python_version": runtime.python_version,
    }))
    launcher = esp_idf_command_executable(ctx, runtime)
    runfiles = ctx.runfiles(files = [binding] + launcher.outputs, transitive_files = package.files).merge(runtime.runfiles)
    environment = {
        "RULES_ESP_IDF_FLASH_BINDING": esp_idf_command_runfile(ctx, binding),
        "RULES_ESP_IDF_FLASH_PORT": port,
    }
    if getattr(ctx.attr, "encrypted", False):
        environment["RULES_ESP_IDF_ENCRYPTED_FLASH"] = "1"
    return_environment = esp_idf_command_environment(runtime, environment)
    return [
        DefaultInfo(files = depset(launcher.outputs + [binding]), executable = launcher.executable, runfiles = runfiles),
        return_environment,
    ]

esp_idf_flash_command = rule(
    doc = "Flash a prepared package with this SDK's local executable runtime.",
    implementation = _esp_idf_flash_command_impl,
    executable = True,
    attrs = {
        "encrypted": attr.bool(doc = "Explicit SDK development encrypted-download mode."),
        "sdk": attr.label(mandatory = True, providers = [EspIdfSdkSourceInfo]),
        "runtime": attr.label(mandatory = True, providers = [EspIdfFlashRuntimeInfo]),
        "package": attr.label(default = "//tools:package"),
        "port": attr.label(default = "//tools:port", providers = [EspIdfCommandPortInfo]),
    },
)
