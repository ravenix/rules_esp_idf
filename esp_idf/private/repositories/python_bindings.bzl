"""Declare SDK-owned lazy repositories without reading any resolved package pins."""

load(":managed_inputs.bzl", "esp_idf_managed_inputs_repository")
load(":python_binding.bzl", "esp_idf_python_binding_repository")
load(":python_requirements.bzl", "ESP_IDF_PYTHON_GROUPS", "ESP_IDF_PYTHON_SOURCE_PACKAGES")
load(":python_resolution.bzl", "esp_idf_python_resolution_repository")
load(":python_runtime_entry.bzl", "esp_idf_python_runtime_entry_repository")
load(":python_runtime_impl.bzl", "esp_idf_python_runtime_repository")
load(":python_snapshot.bzl", "esp_idf_python_snapshot_repository")
load(":python_source.bzl", "esp_idf_python_source_repository")
load(":python_wheels.bzl", "esp_idf_python_artifact_plan", "esp_idf_python_binary_repository")

def esp_idf_declare_python(name, release, index_url = "", execution_host = "", base = None, python = None, python_version = "", resolver = None, selection = None):
    """Wire one independent runtime; actual lock reads belong to repo callbacks.

    Args:
        name: Stable internal runtime name.
        release: SDK release descriptor.
        index_url: Explicit SDK package mirror, empty keeps tooling defaults.
        execution_host: Foreign or explicit worker platform; empty is the import host.
        base: Local import binding constraining a worker snapshot.
        python: Private test interpreter override.
        python_version: Private test policy override.
        resolver: Private test resolver override.
        selection: Explicit SDK composition interpreter descriptor.

    Returns:
        Canonical runtime and binding labels, without materializing either repo.
    """
    metadata = "@" + name + "_binding//:python.json"
    resolution = "@" + name + "_resolution//:requirements_lock.txt"
    snapshot = "@" + name + "_snapshot//:"
    esp_idf_python_binding_repository(name = name + "_binding", release = release, runtime = name, base = base, execution_host = execution_host, python = python, python_version = python_version, selection = selection, index_url = index_url, lock = snapshot + "requirements_lock.txt", resolution = resolution, environment = "@" + name + "//:environment")
    esp_idf_python_resolution_repository(name = name + "_resolution", release = release, metadata = metadata, execution_host = execution_host, base = base, resolver = resolver)
    esp_idf_python_snapshot_repository(name = name + "_snapshot", source = resolution, metadata = metadata)
    roots = []
    for group in ESP_IDF_PYTHON_GROUPS:
        package = name + "_" + group
        esp_idf_python_artifact_plan(name = package + "_plan", metadata = metadata, lock = snapshot + group + ".txt", source = group in ESP_IDF_PYTHON_SOURCE_PACKAGES, build_backend = group == "backend", backend = "@" + name + "_backend//:site-packages" if group in ESP_IDF_PYTHON_SOURCE_PACKAGES else None)
        if group in ESP_IDF_PYTHON_SOURCE_PACKAGES:
            esp_idf_python_source_repository(name = package, metadata = metadata, plan = "@" + package + "_plan//:artifacts.json", backend = "@" + name + "_backend//:site-packages")
        else:
            esp_idf_python_binary_repository(name = package, metadata = metadata, plan = "@" + package + "_plan//:artifacts.json", pure_only = bool(execution_host) and group == "backend")
        roots.append("@" + package + "//:site-packages")
    if not execution_host:
        esp_idf_managed_inputs_repository(name = name + "_managed_inputs", metadata = metadata, roots = roots)
    esp_idf_python_runtime_repository(name = name + "_installed", metadata = metadata, roots = roots, managed_inputs = "@" + name + "_managed_inputs//:inputs.json" if not execution_host else None)
    esp_idf_python_runtime_entry_repository(name = name, resolution = resolution, runtime = "@" + name + "_installed//:runtime.json", execution_only = bool(execution_host))
    return struct(runtime = "@" + name + "//:runtime.json", metadata = metadata)
