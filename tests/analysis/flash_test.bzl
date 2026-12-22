"""SDK-free command selection, provider forwarding and configuration isolation."""

load("@bazel_skylib//lib:unittest.bzl", "analysistest", "asserts")
load("//esp_idf:providers.bzl", "EspIdfPackageInfo")

# Tests exercise the private operator provider.
# buildifier: disable=bzl-visibility
load("//esp_idf/private/rules:providers.bzl", "EspIdfFlashRuntimeInfo")

# Origin: Public tools/BUILD.bazel operator setting labels.
# Rationale: Tests assert command transition isolation using canonical public labels.
_ESP_IDF_PACKAGE_FLAG = str(Label("//tools:package"))

# Origin: Public tools/BUILD.bazel operator setting labels.
# Rationale: Tests assert command transition isolation using canonical public labels.
_ESP_IDF_PORT_FLAG = str(Label("//tools:port"))

def _esp_idf_driver_impl(ctx):
    output = ctx.actions.declare_file(ctx.label.name)
    ctx.actions.symlink(output = output, target_file = ctx.file.source, is_executable = True)
    return [DefaultInfo(executable = output)]

esp_idf_fixture_driver = rule(implementation = _esp_idf_driver_impl, executable = True, attrs = {"source": attr.label(allow_single_file = True)})

# buildifier: disable=unused-variable
def _esp_idf_selected_transition_impl(settings, attr):
    return {_ESP_IDF_PACKAGE_FLAG: str(Label(":package_metadata")), _ESP_IDF_PORT_FLAG: "fixture-port"}

_esp_idf_selected_transition = transition(implementation = _esp_idf_selected_transition_impl, inputs = [], outputs = [_ESP_IDF_PACKAGE_FLAG, _ESP_IDF_PORT_FLAG])

EspIdfFlashProbeInfo = provider("Direct and flag-selected package/runtime configurations.", fields = ["direct", "selected", "runtime_direct", "runtime_selected"])

def _esp_idf_flash_probe_impl(ctx):
    return [EspIdfFlashProbeInfo(direct = ctx.attr.direct[EspIdfPackageInfo], selected = ctx.attr.selected[0][EspIdfPackageInfo], runtime_direct = ctx.attr.runtime_direct[EspIdfFlashRuntimeInfo], runtime_selected = ctx.attr.runtime_selected[0][EspIdfFlashRuntimeInfo])]

esp_idf_flash_probe = rule(
    implementation = _esp_idf_flash_probe_impl,
    attrs = {
        "direct": attr.label(default = ":package_metadata"),
        "selected": attr.label(default = "//tools:package", cfg = _esp_idf_selected_transition),
        "runtime_direct": attr.label(default = ":operator_runtime"),
        "runtime_selected": attr.label(default = ":operator_runtime", cfg = _esp_idf_selected_transition),
        "_allowlist_function_transition": attr.label(default = "@bazel_tools//tools/allowlists/function_transition_allowlist"),
    },
)

def _esp_idf_flash_configuration_test_impl(ctx):
    env = analysistest.begin(ctx)
    probe = analysistest.target_under_test(env)[EspIdfFlashProbeInfo]
    asserts.equals(env, probe.direct.flasher_args.path, probe.selected.flasher_args.path)
    asserts.equals(env, sorted([file.path for file in probe.direct.files.to_list()]), sorted([file.path for file in probe.selected.files.to_list()]))
    asserts.false(env, any(["operator_driver" in file.path for file in probe.selected.files.to_list()]))
    asserts.equals(env, probe.runtime_direct.executable.path, probe.runtime_selected.executable.path)
    return analysistest.end(env)

esp_idf_flash_configuration_test = analysistest.make(_esp_idf_flash_configuration_test_impl)

def _esp_idf_flash_command_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)
    asserts.true(env, target[DefaultInfo].files_to_run.executable != None)
    paths = [file.path for file in target[DefaultInfo].default_runfiles.files.to_list()]
    asserts.true(env, any([path.endswith("/flasher_args.json") for path in paths]))
    asserts.true(env, any([path.endswith("/operator_driver") for path in paths]))
    asserts.true(env, "RULES_ESP_IDF_FLASH_BINDING" in target[RunEnvironmentInfo].environment)
    asserts.equals(env, "fixture-port", target[RunEnvironmentInfo].environment["RULES_ESP_IDF_FLASH_PORT"])
    return analysistest.end(env)

esp_idf_flash_command_test = analysistest.make(_esp_idf_flash_command_test_impl, config_settings = {_ESP_IDF_PACKAGE_FLAG: str(Label(":package_metadata")), _ESP_IDF_PORT_FLAG: "fixture-port"})

def _esp_idf_missing_package_test_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.expect_failure(env, "Select an esp_idf_package with")
    return analysistest.end(env)

esp_idf_missing_flash_package_test = analysistest.make(_esp_idf_missing_package_test_impl, expect_failure = True)

def _esp_idf_mismatched_sdk_test_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.expect_failure(env, "Flash SDK and package belong to different SDKs")
    return analysistest.end(env)

esp_idf_mismatched_flash_sdk_test = analysistest.make(_esp_idf_mismatched_sdk_test_impl, expect_failure = True, config_settings = {_ESP_IDF_PACKAGE_FLAG: str(Label(":package_metadata")), _ESP_IDF_PORT_FLAG: "fixture-port"})

def _esp_idf_missing_port_test_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.expect_failure(env, "Select a serial port with")
    return analysistest.end(env)

esp_idf_missing_flash_port_test = analysistest.make(_esp_idf_missing_port_test_impl, expect_failure = True, config_settings = {_ESP_IDF_PACKAGE_FLAG: str(Label(":package_metadata"))})
