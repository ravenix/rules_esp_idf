"""Parse and project exact SDK locks without loading bootstrap acquisition."""

load("@rules_python//python:pip.bzl", "pip_utils")
load("@rules_python//python/pip_install:requirements_parser.bzl", esp_idf_parse_requirements = "parse")

def esp_idf_python_requirements(content):
    """Read the platform-specific, hash-locked uv snapshot using rules_python.

    Args:
        content: Complete generated requirements lock or reviewed tooling inventory.

    Returns:
        A map from normalized distribution names to complete hashed requirements.
    """
    parsed = esp_idf_parse_requirements(content)
    if parsed.options:
        fail("ESP-IDF snapshots must not contain index or installer options")
    requirements = {}
    for name, requirement in parsed.requirements:
        name = pip_utils.normalize_name(name)
        if name in requirements or "==" not in requirement or "--hash=sha256:" not in requirement:
            fail("Expected one hash-locked pin per distribution: " + name)
        requirements[name] = requirement
    return requirements

def esp_idf_python_versions(content):
    """Project parsed exact requirements to normalized package versions.

    Args:
        content: Complete generated snapshot content.

    Returns:
        Exact versions keyed by rules_python-normalized distribution name."""
    parsed = esp_idf_parse_requirements(content)
    if parsed.options:
        fail("Python snapshots must not contain installer options")
    versions = {}
    for name, requirement in parsed.requirements:
        name = pip_utils.normalize_name(name)
        if "==" not in requirement:
            fail("Python snapshots require exact pins: " + name)
        version = requirement.split("==", 1)[1].split(";", 1)[0].strip().split(" ", 1)[0]
        if not version or "*" in version or (name in versions and versions[name] != version):
            fail("Ambiguous Python package pin: " + name)
        versions[name] = version
    return versions

# Origin: ADR 0005 source-wheel isolation for esptool and future.
# Rationale: Reviewed exceptions needing source-wheel treatment, not inferred from index availability.
ESP_IDF_PYTHON_SOURCE_PACKAGES = ["esptool", "future"]

# Origin: python_snapshot.bzl group files and ADR 0005.
# Rationale: Group schema combines binary/backend roles with the explicit source exceptions.
ESP_IDF_PYTHON_GROUPS = ["binary", "backend"] + ESP_IDF_PYTHON_SOURCE_PACKAGES
