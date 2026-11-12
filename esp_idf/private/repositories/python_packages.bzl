"""Reviewed bootstrap wheels through the public rules_python compatibility API."""

load("@rules_python//python/pip_install:pip_repository.bzl", "whl_library")

def esp_idf_python_package(name, requirement, python, *, environment = {}, index_url = ""):
    """Provision a reviewed bootstrap wheel through the public compatibility API."""

    # Standalone pip fallback takes its index via CLI args. The native index_url
    # attribute also records provenance.
    whl_library(
        name = name,
        requirement = requirement,
        python_interpreter_target = python,
        download_only = True,
        extra_pip_args = ["--require-hashes", "--only-binary=:all:", "--no-cache-dir", "--no-build-isolation"] + (["--index-url=" + index_url] if index_url else []),
        environment = dict(environment, PYTHONNOUSERSITE = "1", PYTHONDONTWRITEBYTECODE = "1", PYTHONHASHSEED = "0", SOURCE_DATE_EPOCH = "315532800"),
        index_url = index_url,
        isolated = True,
        enable_implicit_namespace_pkgs = True,
        dep_template = "@esp_python_tool_{name}//:{target}",
    )
