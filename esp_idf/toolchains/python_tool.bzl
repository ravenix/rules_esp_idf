"""SDK provenance and configuration boundaries around rules_python executables."""

load("@rules_python//python:defs.bzl", "py_binary")
load("@rules_python//python:py_runtime_info.bzl", "PyRuntimeInfo")
load("//esp_idf/private/commands:settings.bzl", "ESP_IDF_COMMAND_PACKAGE", "ESP_IDF_COMMAND_PORT", "esp_idf_cleared_command_selection")
load("//esp_idf/private/rules:request.bzl", "ESP_IDF_ENTRY_TESTONLY", "ESP_IDF_IMAGE_REQUEST", "ESP_IDF_LINK_DEPENDENCIES", "esp_idf_cleared_request")
load("//esp_idf/toolchains:settings.bzl", "ESP_IDF_C_FLAGS", "ESP_IDF_LIBC", "ESP_IDF_MACHINE_FLAGS")

EspIdfPythonActionInfo = provider("An execution-configured Python binary and its SDK snapshot.", fields = {"host": "Dependency platform of the SDK snapshot.", "release": "SDK release descriptor owning this snapshot.", "executable": "rules_python FilesToRunProvider, including launcher and runfiles.", "arguments": "Snapshot argument prefix for the selected entry point.", "lock": "Lock belonging to this SDK contract.", "files": "Complete declared binary and snapshot inputs."})

def _esp_idf_impl(ctx):
    runtime = ctx.attr.binary[PyRuntimeInfo]
    if runtime.interpreter == None:
        fail("ESP execution tools require a hermetic Python interpreter artifact")
    binary = ctx.attr.binary[DefaultInfo]
    files = depset([ctx.file.lock], transitive = [binary.files, binary.default_runfiles.files, binary.data_runfiles.files])
    return [DefaultInfo(files = files), EspIdfPythonActionInfo(host = ctx.attr.host, release = ctx.attr.release, executable = binary.files_to_run, arguments = [ctx.file.lock.path] + ctx.attr.arguments, lock = ctx.file.lock, files = files)]

# Origin: rules_python python/config_settings:python_version.
# Rationale: Canonical label identity follows repository mapping, not a copied version.
_ESP_IDF_PYTHON_VERSION = str(Label("@rules_python//python/config_settings:python_version"))

# Origin: root BUILD.bazel:active_context.
# Rationale: Internal transition key shared by execution and operator normalization.
_ESP_IDF_ACTIVE_CONTEXT = str(Label("//:active_context"))

def _esp_idf_version_impl(_settings, attr):
    # Package preparation depends on Python and the worker, never on an ESP
    # publication's context or machine settings. Keep the execution platform and
    # all rules_python settings apart from the explicitly requested version.
    result = esp_idf_cleared_request()
    result.update(esp_idf_cleared_command_selection())
    result.update({
        _ESP_IDF_PYTHON_VERSION: attr.python_version,
        _ESP_IDF_ACTIVE_CONTEXT: str(Label("//:_unconfigured")),
        str(ESP_IDF_MACHINE_FLAGS): [],
        str(ESP_IDF_C_FLAGS): [],
        str(ESP_IDF_LIBC): "",
    })
    return result

_esp_idf_version = transition(implementation = _esp_idf_version_impl, inputs = [], outputs = [_ESP_IDF_PYTHON_VERSION, _ESP_IDF_ACTIVE_CONTEXT, str(ESP_IDF_MACHINE_FLAGS), str(ESP_IDF_C_FLAGS), str(ESP_IDF_LIBC), str(ESP_IDF_LINK_DEPENDENCIES), str(ESP_IDF_IMAGE_REQUEST), str(ESP_IDF_ENTRY_TESTONLY), ESP_IDF_COMMAND_PACKAGE, ESP_IDF_COMMAND_PORT])

_esp_idf_python_action_binding = rule(implementation = _esp_idf_impl, cfg = _esp_idf_version, attrs = {
    "host": attr.string(mandatory = True),
    "release": attr.string(mandatory = True),
    "python_version": attr.string(mandatory = True, doc = "Exact Python major/minor version for this SDK runtime."),
    "_allowlist_function_transition": attr.label(default = "@bazel_tools//tools/allowlists/function_transition_allowlist"),
    "binary": attr.label(mandatory = True, executable = True, cfg = "target", providers = [PyRuntimeInfo], doc = "Standard Python binary inheriting the normalized worker configuration."),
    "lock": attr.label(mandatory = True, allow_single_file = True, doc = "Hash-locked requirements input artifact."),
    "arguments": attr.string_list(doc = "Entry-point arguments following the snapshot path."),
})

def esp_idf_python_action_tool(name, main, lock, host, release, python_version, deps = [], arguments = [], preparation_constraints = [], **kwargs):
    """Bind an SDK snapshot to a standard worker-selected py_binary.

    The binary inherits the binding's normalization transition; its own public
    rules_python transition owns launcher and Python-version configuration.
    Preparation constraints select where Bazel constructs the standard binary;
    they preserve its target interpreter and the eventual action worker.
    Custom entry points retain the lock-first action protocol.
    """
    binary = name + "_binary"
    py_binary(
        name = binary,
        srcs = [main],
        main = main,
        data = [lock],
        deps = deps,
        python_version = python_version,
        stamp = 0,
        legacy_create_init = False,
        interpreter_args = ["-B", "-s"],
        env = {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1"},
        config_settings = {str(Label("@rules_python//python/config_settings:bootstrap_impl")): "script"},
        exec_compatible_with = preparation_constraints,
        visibility = ["//visibility:private"],
        testonly = kwargs.get("testonly", False),
    )
    _esp_idf_python_action_binding(name = name, binary = ":" + binary, lock = lock, host = host, release = release, python_version = python_version, arguments = arguments, **kwargs)
