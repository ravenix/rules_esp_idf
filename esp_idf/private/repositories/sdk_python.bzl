"""SDK Python policy and lazy selection, separate from interpreter materialization."""

load(":python_bindings.bzl", "esp_idf_declare_python")
load(":python_inputs.bzl", "esp_idf_python_version")
load(":release_catalog.bzl", "ESP_IDF_CONSTRAINTS")

def esp_idf_sdk_python_policy(tags):
    """Derive series versions and statically provisioned host bindings.

    Args:
        tags: SDK declarations, including explicit version or complete bindings.

    Returns:
        Series versions and lazy host labels, without provisioning interpreters.
    """

    # Bootstrap dependencies require 3.12 independently of SDK compatibility.
    # Every derived host repository must be explicitly imported in MODULE.bazel.
    versions = {"3.12": True}
    series = {}
    for sdk_series, entry in sorted(ESP_IDF_CONSTRAINTS.items()):
        esp_idf_python_version(sdk_series)
        version = esp_idf_python_version(entry.python_version)
        versions[version] = True
        series[sdk_series] = version
    for tag in tags:
        if tag.python_interpreter and not tag.python_version:
            fail("SDK Python interpreter requires python_version together with its label")
        if tag.python_version:
            version = esp_idf_python_version(tag.python_version)
            if not tag.python_interpreter and version not in versions:
                fail("SDK Python version has no statically provisioned host interpreter binding: " + version + "; provide python_interpreter and a matching BUILD toolchain")
    return struct(
        series = series,
        interpreters = {version: Label("@python_" + version.replace(".", "_") + "_host//:python") for version in sorted(versions)},
    )

def _esp_idf_selection_impl(ctx):
    if ctx.attr.source:
        # Observe mutable SDK version metadata directly. A cached generated
        # facade alone need not revisit its source repository during selection.
        ctx.watch(ctx.path(ctx.attr.source).dirname.get_child("tools", "cmake", "version.cmake"))
    release = json.decode(ctx.read(ctx.attr.release))
    version = ctx.attr.python_version or ctx.attr.series.get(release["series"])
    if not version:
        fail("No Python version configured for SDK series " + release["series"] + "; select python_version on this SDK")
    interpreter = ctx.attr.interpreter or ctx.attr.interpreters.get(version)
    if not interpreter:
        fail("SDK Python version has no host interpreter binding: " + version)
    ctx.file("selection.json", json.encode(dict(python = str(interpreter), python_version = version)) + "\n", executable = False)
    ctx.file("BUILD.bazel", 'exports_files(["selection.json"], visibility=["//visibility:public"])\n')
    return ctx.repo_metadata(reproducible = True)

_esp_idf_selection = repository_rule(implementation = _esp_idf_selection_impl, attrs = {
    "release": attr.label(mandatory = True),
    "source": attr.label(allow_single_file = True),
    "python_version": attr.string(),
    "interpreter": attr.label(allow_single_file = True),
    "series": attr.string_dict(),
    "interpreters": attr.string_keyed_label_dict(mandatory = True),
})

def esp_idf_declare_sdk_python(name, release, index_url, configuration, python_version = "", interpreter = None, source = None):
    """Declare one SDK pipeline without reading runtimes, locks or interpreters.

    Args:
        name: SDK-owned runtime repository name.
        release: Explicit SDK release descriptor label.
        index_url: Optional isolated SDK package index.
        configuration: Catalog-derived versions and automatic host bindings.
        python_version: Optional SDK version overriding its actual series policy.
        interpreter: Optional complete SDK-specific binding, requiring a version.
        source: Original local SDK anchor whose mutable version selects Python.

    Returns:
        Runtime and binding labels without materialization.
    """
    if interpreter and not python_version:
        fail("SDK Python interpreter requires python_version together with its label")
    if python_version:
        esp_idf_python_version(python_version)
        if not interpreter and python_version not in configuration.interpreters:
            fail("SDK Python version has no host interpreter binding: " + python_version)
    _esp_idf_selection(name = name + "_selection", release = release, source = source, python_version = python_version, interpreter = interpreter, series = configuration.series, interpreters = configuration.interpreters)
    return esp_idf_declare_python(name, release, index_url = index_url, selection = "@" + name + "_selection//:selection.json")
