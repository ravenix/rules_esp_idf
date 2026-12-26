"""One SDK-owned runtime over shared, completely watched package roots."""

load(":host_platforms.bzl", "esp_idf_host_platform")
load(":python_inputs.bzl", "esp_idf_python_package_target")

def _esp_idf_runtime_impl(ctx):
    metadata = json.decode(ctx.read(ctx.attr.metadata))
    roots = ctx.attr.roots
    for root in roots:
        ctx.watch_tree(ctx.path(root))
    ctx.file("python.json", ctx.read(ctx.attr.metadata), executable = False)
    ctx.file("environment", ctx.read(ctx.attr.metadata), executable = False)
    ctx.file("paths.json", json.encode([str(root) for root in roots]) + "\n", executable = False)
    ctx.file("requirements.bzl", "all_requirements = " + repr([str(esp_idf_python_package_target(root)) for root in roots]) + "\n", executable = False)
    packages = "@@" + ctx.name + "//:requirements.bzl"
    if metadata.get("schema") != 1:
        fail("Unsupported ESP-IDF Python snapshot metadata")
    ctx.file("requirements_lock.txt", ctx.read(Label(metadata["lock"])), executable = False)
    body = 'load("@rules_python//python:defs.bzl", "py_binary", "py_library")\n'
    body += "load(" + repr(str(Label("//esp_idf/toolchains:python_tool.bzl"))) + ', "esp_idf_python_action_tool")\n'
    body += "load(" + repr(str(Label("//esp_idf/private/rules:compilation_tools.bzl"))) + ', "esp_idf_compilation_tool")\n'
    body += "load(" + repr(str(Label("//esp_idf/private/rules:flash_runtime.bzl"))) + ', "esp_idf_local_flash_runtime")\n'
    body += "load(" + repr(packages) + ', "all_requirements")\n'
    body += "runtime_requirements = all_requirements\n"
    body += 'package(default_visibility = ["//visibility:public"])\n'
    entry = str(Label("//esp_idf/private/runtime:checked_entry.py"))
    preparation_constraints = esp_idf_host_platform(metadata["resolution_host"]).constraints if metadata.get("execution_only") else []
    bootstrap = ', stamp = 0, interpreter_args = ["-B", "-s"], config_settings = ' + repr({str(Label("@rules_python//python/config_settings:bootstrap_impl")): "script"})
    body += 'py_binary(name = "tools", legacy_create_init = False, env = {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1"}, srcs = [' + repr(entry) + "], main = " + repr(entry) + ", args = " + repr(["--runfile", ctx.name + "/requirements_lock.txt", metadata["python_version"]]) + ", python_version = " + repr(metadata["python_version"]) + ', data = ["requirements_lock.txt"], deps = runtime_requirements + ' + repr([str(Label("//esp_idf/private/runtime:tools_sources")), str(Label("//esp_idf/private/runtime:runtime_sources"))]) + bootstrap + ")\n"
    body += 'esp_idf_python_action_tool(name = "_action_tools", main = ' + repr(entry) + ', lock = "requirements_lock.txt", arguments = ' + repr([metadata["python_version"]]) + ", python_version = " + repr(metadata["python_version"]) + ", preparation_constraints = " + repr(preparation_constraints) + ", host = " + repr(metadata["host"]) + ", release = " + repr(metadata["release"]) + ", deps = runtime_requirements + " + repr([str(Label("//esp_idf/private/runtime:tools_sources")), str(Label("//esp_idf/private/runtime:runtime_sources"))]) + ")\n"
    body += 'esp_idf_python_action_tool(name = "_compiler_tools", main = ' + repr(str(Label("//esp_idf/private/runtime:compiler_entry.py"))) + ', lock = "requirements_lock.txt", arguments = ' + repr([metadata["python_version"]]) + ", python_version = " + repr(metadata["python_version"]) + ", preparation_constraints = " + repr(preparation_constraints) + ", host = " + repr(metadata["host"]) + ", release = " + repr(metadata["release"]) + ", deps = runtime_requirements + " + repr([str(Label("//esp_idf/private/runtime:compiler_sources"))]) + ")\n"
    body += 'esp_idf_python_action_tool(name = "_security_tools", main = ' + repr(str(Label("//esp_idf/private/runtime:security_entry.py"))) + ', lock = "requirements_lock.txt", arguments = ' + repr([metadata["python_version"]]) + ", python_version = " + repr(metadata["python_version"]) + ", preparation_constraints = " + repr(preparation_constraints) + ", host = " + repr(metadata["host"]) + ", release = " + repr(metadata["release"]) + ", deps = runtime_requirements + " + repr([str(Label("//esp_idf/private/runtime:security_sources"))]) + ")\n"
    body += 'esp_idf_compilation_tool(name = "action_tools", tool = ":_action_tools", compiler = ":_compiler_tools", security = ":_security_tools")\n'
    body += 'py_library(name = "flash", data = ["requirements_lock.txt"], deps = runtime_requirements + ' + repr([str(Label("//esp_idf/private/runtime:flash_command_sources")), str(Label("//esp_idf/private/runtime:runtime_sources"))]) + ")\n"
    body += 'py_binary(name = "flash_driver", legacy_create_init = False, env = {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1"}, srcs = [' + repr(str(Label("//esp_idf/private/runtime:flash_command_entry.py"))) + "], main = " + repr(str(Label("//esp_idf/private/runtime:flash_command_entry.py"))) + ", python_version = " + repr(metadata["python_version"]) + ', deps = [":flash"]' + bootstrap + ")\n"
    encryption_entry = str(Label("//esp_idf/private/runtime:encryption_command_entry.py"))
    body += 'py_binary(name = "encryption_driver", legacy_create_init = False, env = {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1"}, srcs = [' + repr(encryption_entry) + "], main = " + repr(encryption_entry) + ", python_version = " + repr(metadata["python_version"]) + ", deps = runtime_requirements + " + repr([str(Label("//esp_idf/private/runtime:encryption_command_sources"))]) + bootstrap + ")\n"
    provision_entry = str(Label("//esp_idf/private/runtime:provision_command_entry.py"))
    body += 'py_binary(name = "provision_driver", legacy_create_init = False, env = {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1"}, srcs = [' + repr(provision_entry) + "], main = " + repr(provision_entry) + ", python_version = " + repr(metadata["python_version"]) + ", deps = runtime_requirements + " + repr([str(Label("//esp_idf/private/runtime:provision_command_sources"))]) + bootstrap + ")\n"
    if not metadata.get("execution_only"):
        body += "esp_idf_local_flash_runtime(name=\"flash_runtime\", binary=\":flash_driver\", release=" + repr(metadata["release"]) + ", python_metadata=" + repr(str(ctx.attr.metadata)) + ", host=" + repr(metadata["host"]) + ", python_version=" + repr(metadata["python_version"]) + ", lock_runfile=" + repr(ctx.name + "/requirements_lock.txt") + ")\n"
        body += "esp_idf_local_flash_runtime(name=\"encryption_runtime\", binary=\":encryption_driver\", release=" + repr(metadata["release"]) + ", python_metadata=" + repr(str(ctx.attr.metadata)) + ", host=" + repr(metadata["host"]) + ", python_version=" + repr(metadata["python_version"]) + ", lock_runfile=" + repr(ctx.name + "/requirements_lock.txt") + ")\n"
        body += "esp_idf_local_flash_runtime(name=\"provision_runtime\", binary=\":provision_driver\", release=" + repr(metadata["release"]) + ", python_metadata=" + repr(str(ctx.attr.metadata)) + ", host=" + repr(metadata["host"]) + ", python_version=" + repr(metadata["python_version"]) + ", lock_runfile=" + repr(ctx.name + "/requirements_lock.txt") + ")\n"
    body += 'exports_files(["runtime.json", "requirements_lock.txt", "environment", "paths.json", "requirements.bzl", "python.json"])\n'
    ctx.file("BUILD.bazel", body)

    # Names come from the repository context, never from guessed module names.
    # buildifier: disable=canonical-repository
    ctx.file("runtime.json", json.encode_indent(dict(schema = 1, managed_inputs = str(ctx.attr.managed_inputs) if ctx.attr.managed_inputs else None, host = metadata.get("host"), metadata = str(ctx.attr.metadata), release = metadata["release"], python = metadata["python"], python_version = metadata["python_version"], environment = metadata["environment"], lock = metadata["lock"], packages = packages, source_packages = [], index_url = metadata.get("index_url", ""), tools = "@@" + ctx.name + "//:tools", action_tools = "@@" + ctx.name + "//:action_tools", flash = "@@" + ctx.name + "//:flash", flash_driver = "@@" + ctx.name + "//:flash_driver", lock_runfile = ctx.name + "/requirements_lock.txt")) + "\n", executable = False)
    return ctx.repo_metadata(reproducible = True)

esp_idf_python_runtime_repository = repository_rule(implementation = _esp_idf_runtime_impl, attrs = {
    "metadata": attr.label(mandatory = True),
    "managed_inputs": attr.label(),
    "roots": attr.label_list(mandatory = True),
})
