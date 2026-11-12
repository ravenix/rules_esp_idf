"""Stable SDK lock and independent binary/backend/source projections."""

load(":python_requirements.bzl", "ESP_IDF_PYTHON_GROUPS", "ESP_IDF_PYTHON_SOURCE_PACKAGES", "esp_idf_python_requirements", "esp_idf_python_versions")

def _esp_idf_snapshot_impl(ctx):
    content = ctx.read(ctx.attr.source)
    requirements = esp_idf_python_requirements(content)
    groups = {group: [] for group in ESP_IDF_PYTHON_GROUPS}
    for name, requirement in sorted(requirements.items()):
        group = "backend" if name == "setuptools" else name if name in ESP_IDF_PYTHON_SOURCE_PACKAGES else "binary"
        groups[group].append(requirement)
    ctx.file("requirements_lock.txt", content, executable = False)
    for group, pins in groups.items():
        ctx.file(group + ".txt", "\n".join(pins) + ("\n" if pins else ""), executable = False)
    ctx.file("python.json", ctx.read(ctx.attr.metadata), executable = False)
    ctx.file("versions.txt", "\n".join([name + "==" + version for name, version in sorted(esp_idf_python_versions(content).items())]) + "\n", executable = False)
    ctx.file("BUILD.bazel", 'exports_files(["requirements_lock.txt", "python.json", "versions.txt", "binary.txt", "backend.txt", "esptool.txt", "future.txt"], visibility=["//visibility:public"])\n')
    return ctx.repo_metadata(reproducible = True)

esp_idf_python_snapshot_repository = repository_rule(implementation = _esp_idf_snapshot_impl, attrs = {
    "source": attr.label(mandatory = True),
    "metadata": attr.label(mandatory = True),
})
