"""Check a tool process against its SDK's Python snapshot without network access."""

from importlib import metadata
from pathlib import Path
import sys


def _esp_idf_requirements(content):
    from packaging.requirements import Requirement

    for line in content.splitlines():
        line = line.strip().rstrip("\\").strip()
        if not line or line.startswith(("#", "--")):
            continue
        requirement = Requirement(line)
        if not requirement.marker or requirement.marker.evaluate():
            yield requirement


def _esp_idf_check_interpreter(python_version):
    actual = f"{sys.version_info.major}.{sys.version_info.minor}"
    if actual != python_version:
        raise ValueError(f"SDK Python runtime requires {python_version}, got {actual}")


def esp_idf_check_requirements(content, python_version):
    """Reject an interpreter or installed distribution from another SDK runtime."""
    _esp_idf_check_interpreter(python_version)
    for requirement in _esp_idf_requirements(content):
        if metadata.version(requirement.name) not in requirement.specifier:
            raise ValueError(
                f"SDK Python package differs from snapshot: {requirement.name}"
            )


def _esp_idf_check_wheels(distributions, available_tags):
    from packaging.tags import parse_tag, sys_tags

    supported = set(sys_tags() if available_tags is None else available_tags)
    for name, distribution in distributions:
        wheel = distribution.read_text("WHEEL")
        if wheel is None:
            raise ValueError(f"Missing wheel platform metadata: {name}")
        tags = set()
        for field in wheel.splitlines():
            if field.startswith("Tag: "):
                tags.update(parse_tag(field[5:]))
        if not tags.intersection(supported):
            raise ValueError(
                f"SDK Python wheel is incompatible with the execution platform: {name}"
            )


def esp_idf_check_snapshot(content, python_version, available_tags=None):
    """Check once per process, sharing parsing/lookups across both policy phases.

    All version checks precede wheel checks, including their error ordering.
    Nothing is cached across tool invocations or execution workers.
    """
    _esp_idf_check_interpreter(python_version)
    distributions = []
    for requirement in _esp_idf_requirements(content):
        distribution = metadata.distribution(requirement.name)
        if distribution.version not in requirement.specifier:
            raise ValueError(
                f"SDK Python package differs from snapshot: {requirement.name}"
            )
        distributions.append((requirement.name, distribution))
    _esp_idf_check_wheels(distributions, available_tags)


def esp_idf_check_runtime(lock_runfile, python_version):
    from python.runfiles import runfiles

    resolver = runfiles.Create()
    path = resolver.Rlocation(lock_runfile) if resolver else None
    if not path or not Path(path).is_file():
        raise ValueError(f"Missing SDK Python snapshot runfile: {lock_runfile}")
    esp_idf_check_snapshot(Path(path).read_text(encoding="utf-8"), python_version)


def esp_idf_check_wheel_platforms(content, available_tags=None):
    """Reject host-built binary wheels when a generator runs on another worker."""
    distributions = (
        (requirement.name, metadata.distribution(requirement.name))
        for requirement in _esp_idf_requirements(content)
    )
    _esp_idf_check_wheels(distributions, available_tags)


def esp_idf_esptool_arguments(arguments, version=None):
    """Translate the stable generator/operator vocabulary to esptool 4's CLI."""
    major = int((version or metadata.version("esptool")).split(".", 1)[0])
    if major >= 5:
        return list(arguments)
    aliases = {
        "--flash-mode": "--flash_mode",
        "--flash-freq": "--flash_freq",
        "--flash-size": "--flash_size",
        "write-flash": "write_flash",
    }
    result = []
    previous = None
    for argument in arguments:
        if previous in ("--before", "--after"):
            argument = argument.replace("-", "_")
        result.append(aliases.get(argument, argument))
        previous = argument
    return result
