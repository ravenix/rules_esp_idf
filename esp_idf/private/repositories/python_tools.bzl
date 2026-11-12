"""Reviewed repository Python tools, materialized exclusively by rules_python."""

load(":extension_metadata.bzl", "esp_idf_extension_metadata")
load(":host_platforms.bzl", "esp_idf_current_host")
load(":python_inputs.bzl", "esp_idf_python_package_executable", "esp_idf_python_package_root", "esp_idf_python_version")
load(":python_packages.bzl", "esp_idf_python_package")
load(":python_requirements.bzl", "esp_idf_python_requirements")

def _esp_idf_descriptor_impl(ctx):
    host = esp_idf_current_host(ctx, ctx.attr.host)
    executable = esp_idf_python_package_executable(ctx.attr.uv, "uv" + host.executable_suffix)
    ctx.file("resolver.json", json.encode(dict(schema = 1, host = host.name, resolution_host = host.name, python = str(ctx.attr.interpreter), python_version = ctx.attr.python_version, resolver_supported = host.name != "linux-armel", executable = str(executable), backend = str(ctx.attr.backend), pip = str(ctx.attr.pip), index_url = ctx.attr.index_url, installer = str(ctx.attr.installer), packaging = str(ctx.attr.packaging), elf_parser = str(ctx.attr.elf_parser))) + "\n")
    ctx.file("BUILD.bazel", 'exports_files(["resolver.json"], visibility=["//visibility:public"])\n')
    return ctx.repo_metadata(reproducible = True)

_esp_idf_descriptor = repository_rule(implementation = _esp_idf_descriptor_impl, attrs = {
    "host": attr.string(mandatory = True),
    "interpreter": attr.label(mandatory = True, allow_single_file = True),
    "python_version": attr.string(mandatory = True),
    "uv": attr.label(mandatory = True),
    "index_url": attr.string(),
    "backend": attr.label(mandatory = True),
    "pip": attr.label(mandatory = True),
    "installer": attr.label(mandatory = True),
    "packaging": attr.label(mandatory = True),
    "elf_parser": attr.label(mandatory = True),
})

def esp_idf_python_tools_interpreter(modules):
    """Select one complete bootstrap binding with explicit root precedence.

    Args:
        modules: Modules contributing bootstrap configuration tags.

    Returns:
        Interpreter label and declared major/minor version.
    """
    defaults, roots = {}, {}
    for module in modules:
        for tag in module.tags.configure:
            if bool(tag.interpreter) != bool(tag.python_version):
                fail("Bootstrap Python requires interpreter and python_version together")
            if tag.interpreter:
                version = esp_idf_python_version(tag.python_version)
                destination = roots if module.is_root else defaults
                destination[(tag.interpreter, version)] = True
    selected = roots or defaults
    if len(selected) != 1:
        fail("One unambiguous bootstrap Python interpreter is required")
    return list(selected.keys())[0]

def esp_idf_python_tools_impl(ctx):
    """Declare reviewed tools using the configured repository interpreter.

    Args:
        ctx: Module extension context with explicit bootstrap configuration.

    Returns:
        Reproducible metadata preserving optional inspection imports.
    """
    if ctx.getenv("RULES_PYTHON_PIP_ISOLATED", "1").lower() in ["0", "false"]:
        fail("ESP-IDF requires isolated rules_python package provisioning")
    root = [tag.index_url.rstrip("/") for module in ctx.modules if module.is_root for tag in module.tags.configure if tag.index_url]
    configured = root or [tag.index_url.rstrip("/") for module in ctx.modules for tag in module.tags.configure if tag.index_url]
    if len({index: True for index in configured}) > 1:
        fail("Conflicting ESP-IDF bootstrap package indexes")
    index_url = configured[0] if configured else ""
    root_hosts = [tag.host for module in ctx.modules if module.is_root for tag in module.tags.configure if tag.host]
    hosts = root_hosts or [tag.host for module in ctx.modules for tag in module.tags.configure if tag.host]
    if len({host: True for host in hosts}) != 1:
        fail("Explicit, unambiguous ESP-IDF bootstrap host policy is required")
    host = esp_idf_current_host(ctx, hosts[0])
    interpreter, python_version = esp_idf_python_tools_interpreter(ctx.modules)
    requirements = esp_idf_python_requirements(ctx.read(Label(":python_tools.txt")))
    for name, requirement in requirements.items():
        # rules_python/pip selects the host wheel from the configured index. No
        # wheel filename, architecture matrix or parallel artifact catalog lives here.
        esp_idf_python_package("esp_python_tool_" + name, requirement, interpreter, index_url = index_url, environment = {"PIP_CONFIG_FILE": host.null_device})
    inspection = esp_idf_python_requirements(ctx.read(Label(":python_inspector.txt")))
    for name, requirement in inspection.items():
        esp_idf_python_package("esp_python_tool_" + name, requirement, interpreter, index_url = index_url, environment = {"PIP_CONFIG_FILE": host.null_device})
    _esp_idf_descriptor(name = "esp_python_tools", host = host.name, interpreter = interpreter, python_version = python_version, index_url = index_url, installer = esp_idf_python_package_root("esp_python_tool_installer"), packaging = esp_idf_python_package_root("esp_python_tool_packaging"), uv = esp_idf_python_package_root("esp_python_tool_uv"), backend = esp_idf_python_package_root("esp_python_tool_setuptools"), pip = esp_idf_python_package_root("esp_python_tool_pip"), elf_parser = esp_idf_python_package_root("esp_python_tool_pyelftools"))
    return esp_idf_extension_metadata(ctx, reproducible = True, optional_imports = True)
