"""Catalog selection and source-repository declarations for independent SDK instances."""

load("//esp_idf/private/repositories:release_catalog.bzl", "ESP_IDF_CONSTRAINTS", "ESP_IDF_RELEASES")
load("//esp_idf/private/repositories:release_metadata.bzl", _esp_idf_read_release = "esp_idf_read_release", _esp_idf_release_version = "esp_idf_release_version")
load("//esp_idf/private/repositories:release_repositories.bzl", _esp_idf_local_sdk = "esp_idf_local_sdk_repository", esp_idf_sdk = "esp_idf_sdk_repository")
load("//esp_idf/private/repositories:sdk.bzl", esp_idf_sdk_facade = "esp_idf_sdk_repository")
load(":constraints.bzl", "esp_idf_live_constraints_repository", _esp_idf_constraints = "esp_idf_constraints_repository")
load(":extension_metadata.bzl", "esp_idf_extension_metadata")
load(":sdk_declarations.bzl", "esp_idf_sdk_declarations")
load(":sdk_metadata.bzl", "ESP_IDF_SDK_METADATA_FILE")
load(":sdk_python.bzl", "esp_idf_declare_sdk_python", "esp_idf_sdk_python_policy")

# Keep the existing public helpers available to consumers.
esp_idf_read_release = _esp_idf_read_release
esp_idf_release_version = _esp_idf_release_version

def esp_idf_release_download(version):
    """Resolve a catalog release and its major/minor constraints before fetching.

    Args:
        version: Exact catalog release, accepting an optional v prefix.

    Returns:
        Error or pinned SDK and constraints download specifications.
    """
    parsed = esp_idf_release_version(version)
    if parsed.error:
        return struct(error = parsed.error)
    if parsed.tag not in ESP_IDF_RELEASES:
        return struct(error = "Unknown ESP-IDF release " + parsed.tag)
    constraints = ESP_IDF_CONSTRAINTS.get(parsed.series)
    if not constraints:
        return struct(error = "Missing ESP-IDF constraints URL for series " + parsed.series)
    sdk = ESP_IDF_RELEASES[parsed.tag]
    return struct(error = None, url = sdk.url, integrity = sdk.integrity, constraints_url = constraints.url)

def esp_idf_latest_release(versions):
    """Select the numerically highest catalog release, including prereleases.

    Args:
        versions: Versions used by this declaration.

    Returns:
        The selected value or declared provider contract.
    """
    if not versions:
        fail("ESP-IDF release catalog is empty")
    parsed = [esp_idf_release_version(value) for value in versions]
    for version in parsed:
        if version.error:
            fail("Invalid ESP-IDF catalog version: " + version.error)
    return sorted([(version.key, version.tag) for version in parsed])[-1][1]

def esp_idf_release_selection(version = "", sdk = None, constraints = None):
    """Validate mutually exclusive selection modes before creating repositories.

    Args:
        version: Version used by this declaration.
        sdk: SDK provider target owning the selected sources and tooling.
        constraints: Constraints used by this declaration.

    Returns:
        The selected value or declared provider contract.
    """
    if bool(sdk) != bool(constraints):
        return struct(error = "SDK and constraints labels must be supplied together")
    if sdk:
        if version:
            return struct(error = "version and SDK/constraints labels are mutually exclusive")
        if sdk.name.rsplit("/", 1)[-1] != "Kconfig":
            return struct(error = "SDK label must point to Kconfig in the SDK root")
        return struct(error = None, local = True, version = None)
    if not version:
        return struct(error = "Explicit SDK version or SDK/constraints labels are required")
    parsed = esp_idf_release_version(version)
    if parsed.error:
        return struct(error = parsed.error)
    if parsed.tag not in ESP_IDF_RELEASES:
        # Upstream names the initial release X.Y, although X.Y.0 is equivalent.
        equivalents = [tag for tag in ESP_IDF_RELEASES if esp_idf_release_version(tag).key == parsed.key]
        if not equivalents:
            return struct(error = "Unknown ESP-IDF release " + parsed.tag + "; available: " + ", ".join(sorted(ESP_IDF_RELEASES)))
        parsed = esp_idf_release_version(equivalents[0])
    download = esp_idf_release_download(parsed.tag)
    if download.error:
        return struct(error = download.error)
    return struct(error = None, local = False, version = parsed.tag)

def esp_idf_sdk_sources_impl(ctx):
    """Declare independent physical sources, constraints and SDK facades.

    Args:
        ctx: SDK module extension context.

    Returns:
        Reproducible extension metadata for exact source declarations.
    """
    tags = {}
    for module in ctx.modules:
        for tag in module.tags.sdk:
            if tag.name in tags:
                fail("Duplicate ESP-IDF SDK: " + tag.name)
            tags[tag.name] = tag
    names, selections = {"esp_idf_sdks": True}, {}
    for name, tag in sorted(tags.items()):
        for repository in [name, name + "_sources", name + "_constraints", name + "_runtime"]:
            if repository in names:
                fail("Duplicate or conflicting ESP-IDF SDK repository: " + repository)
            names[repository] = True
        selection = esp_idf_release_selection(tag.version, tag.source, tag.constraints)
        if selection.error:
            fail(name + ": " + selection.error)
        selections[name] = selection
    python_configuration = esp_idf_sdk_python_policy(tags.values())
    for name, tag in sorted(tags.items()):
        selection = selections[name]
        constraints = "@" + name + "_constraints//file:constraints.txt"
        if selection.local:
            _esp_idf_constraints(name = name + "_constraints", source = tag.constraints)
            _esp_idf_local_sdk(name = name + "_sources", sdk = tag.source, constraints = constraints, constraints_source = tag.constraints)
        else:
            entry = esp_idf_release_download(selection.version)
            esp_idf_live_constraints_repository(name = name + "_constraints", url = entry.constraints_url)
            esp_idf_sdk(name = name + "_sources", version = selection.version, url = entry.url, integrity = entry.integrity, constraints = constraints)
        runtime = esp_idf_declare_sdk_python(name + "_runtime", "@" + name + "//:" + ESP_IDF_SDK_METADATA_FILE, index_url = tag.package_index, configuration = python_configuration, python_version = tag.python_version, interpreter = tag.python_interpreter, source = tag.source)
        esp_idf_sdk_facade(name = name, release = "@" + name + "_sources//:release.json", constraints = constraints, runtime = runtime.runtime, python_metadata = runtime.metadata)
    esp_idf_sdk_declarations(name = "esp_idf_sdks", sdks = {"@" + name + "//:sdk": json.encode(tag.execution_hosts) for name, tag in tags.items()})
    return esp_idf_extension_metadata(ctx, reproducible = True, optional_imports = True)
