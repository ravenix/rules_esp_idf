"""SDK operator runtime, normalized independently of image and worker settings."""

load("//esp_idf/private/commands:settings.bzl", "ESP_IDF_COMMAND_PACKAGE", "ESP_IDF_COMMAND_PORT", "esp_idf_cleared_command_selection")
load("//esp_idf/private/rules:providers.bzl", "EspIdfFlashRuntimeInfo")
load("//esp_idf/private/rules:request.bzl", "ESP_IDF_ENTRY_TESTONLY", "ESP_IDF_IMAGE_REQUEST", "ESP_IDF_LINK_DEPENDENCIES", "esp_idf_cleared_request")
load("//esp_idf/toolchains:settings.bzl", "ESP_IDF_C_FLAGS", "ESP_IDF_LIBC", "ESP_IDF_MACHINE_FLAGS")

# Origin: root BUILD.bazel:active_context.
# Rationale: Internal transition key shared by execution and operator normalization.
_ESP_IDF_ACTIVE_CONTEXT = str(Label("//:active_context"))

# Origin: rules_python python/config_settings:python_version.
# Rationale: Canonical label identity follows repository mapping, not a copied version.
_ESP_IDF_PYTHON_VERSION = str(Label("@rules_python//python/config_settings:python_version"))

# Origin: rules_python python/config_settings:build_python_zip.
# Rationale: Normalize the rules_python setting in operator-only execution transitions.
_ESP_IDF_BUILD_PYTHON_ZIP = str(Label("@rules_python//python/config_settings:build_python_zip"))

# Normalize the native Python option used by Bazel and the
# public rules_python setting used with Starlark Python flag handling.
# Origin: Bazel native --build_python_zip option.
# Rationale: Forward compatibility only; modern rules_python owns the regular setting.
_ESP_IDF_NATIVE_ZIP = ["//command_line_option:build_python_zip"]

# Bazel callback signatures retain parameters even when no inputs are needed.
# buildifier: disable=unused-variable
def _esp_idf_operator_transition_impl(settings, attr):
    result = {
        "//command_line_option:platforms": [str(Label("//esp_idf/toolchains:operator" + ("_" + attr.host.replace("-", "_") if attr.host in ["linux-armel", "linux-armhf"] else "")))],
        _ESP_IDF_ACTIVE_CONTEXT: str(Label("//:_unconfigured")),
        str(ESP_IDF_MACHINE_FLAGS): [],
        str(ESP_IDF_C_FLAGS): [],
        str(ESP_IDF_LIBC): "",
        _ESP_IDF_PYTHON_VERSION: attr.python_version,
        _ESP_IDF_BUILD_PYTHON_ZIP: False,
    }
    result.update(esp_idf_cleared_request())
    result.update(esp_idf_cleared_command_selection())
    for flag in _ESP_IDF_NATIVE_ZIP:
        result[flag] = "false"
    return result

_esp_idf_operator_transition = transition(
    implementation = _esp_idf_operator_transition_impl,
    inputs = [],
    outputs = ["//command_line_option:platforms", _ESP_IDF_ACTIVE_CONTEXT, str(ESP_IDF_MACHINE_FLAGS), str(ESP_IDF_C_FLAGS), str(ESP_IDF_LIBC), _ESP_IDF_PYTHON_VERSION, _ESP_IDF_BUILD_PYTHON_ZIP, str(ESP_IDF_LINK_DEPENDENCIES), str(ESP_IDF_IMAGE_REQUEST), str(ESP_IDF_ENTRY_TESTONLY), ESP_IDF_COMMAND_PACKAGE, ESP_IDF_COMMAND_PORT] + _ESP_IDF_NATIVE_ZIP,
)

def _esp_idf_impl(ctx):
    binary = ctx.attr.binary[DefaultInfo]
    executable = binary.files_to_run.executable
    if executable == None:
        fail("SDK flash driver must be executable")

    # The native Windows launcher starts the un-extensioned script beside it.
    bootstrap = None
    if executable.basename.endswith(".exe"):
        companions = [file for file in binary.files.to_list() if file.path == executable.path[:-4]]
        bootstrap = companions[0] if companions else None
    runfiles = ctx.runfiles(files = [executable]).merge(binary.default_runfiles).merge(binary.data_runfiles)
    environment = ctx.attr.binary[RunEnvironmentInfo] if RunEnvironmentInfo in ctx.attr.binary else None
    return [EspIdfFlashRuntimeInfo(
        executable = executable,
        bootstrap = bootstrap,
        runfiles = runfiles,
        release = ctx.attr.release,
        python_metadata = ctx.attr.python_metadata,
        host = ctx.attr.host,
        python_version = ctx.attr.python_version,
        lock_runfile = ctx.attr.lock_runfile,
        environment = environment.environment if environment else {},
        inherited_environment = environment.inherited_environment if environment else [],
    )]

esp_idf_local_flash_runtime = rule(
    implementation = _esp_idf_impl,
    cfg = _esp_idf_operator_transition,
    attrs = {
        "binary": attr.label(mandatory = True, doc = "SDK-owned local executable with complete runfiles."),
        "release": attr.string(mandatory = True, doc = "Selected SDK release descriptor label."),
        "python_metadata": attr.string(mandatory = True, doc = "Python snapshot provenance label forwarded by the SDK."),
        "host": attr.string(mandatory = True, doc = "ESP-IDF executable-host identifier, including ARM floating-point ABI."),
        "python_version": attr.string(mandatory = True, doc = "Exact Python major/minor version for this SDK runtime."),
        "lock_runfile": attr.string(mandatory = True),
        "_allowlist_function_transition": attr.label(default = "@bazel_tools//tools/allowlists/function_transition_allowlist"),
    },
)
