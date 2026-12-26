"""Declared data and scratch files for SDK catalog and imported-project views."""

import hashlib
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from esp_idf.private.common.quoting import esp_idf_kconfig_quote

if __package__:
    from .rendering import EspIdfTemplates
else:  # Direct adapter invocation.
    from rendering import EspIdfTemplates


def esp_idf_cmake_input_token(relative):
    """A logical CMake path retains its token when other inputs are inserted."""
    return "$CMAKE_INPUT_" + hashlib.sha256(relative.encode("utf-8")).hexdigest()


def esp_idf_kconfig_directories(paths, additional=()):
    """Bind declared include directories outside the existing root scopes."""
    roots = list(dict.fromkeys(Path(path).parent for path in paths))
    for directory in additional:
        directory = Path(directory)
        if not any(directory == root or directory.is_relative_to(root) for root in roots):
            roots.append(directory)
    return roots


@dataclass(frozen=True)
class EspIdfHarnessContext:
    """Presentation inputs; no rendered CMake, filesystem access or callbacks."""

    backend: str
    adapted: bool
    source: str
    capture: str
    metadata: str
    adapter: str
    components: tuple[str, ...]
    manifests: tuple[str, ...]
    versions: tuple[tuple[str, str], ...]
    tee: bool


class EspIdfCmakeHarness:
    """Materialize scratch inputs and render whole programs from plain data."""

    def __init__(self, source, components, kconfig_roots, cmake_inputs, backend, kconfig_root_roles=None, tee=False):
        self.source, self.components = source, components
        self.kconfig_roots, self.cmake_inputs = kconfig_roots, cmake_inputs
        self.kconfig_root_roles = kconfig_root_roles or ["component" if path.name == "Kconfig" else "project" for path in kconfig_roots]
        if len(self.kconfig_root_roles) != len(kconfig_roots) or any(role not in ("component", "project") for role in self.kconfig_root_roles):
            raise ValueError("Invalid declared Kconfig roles")
        selected = backend.name if backend else "v2"
        if selected not in ("v1", "v2"):
            raise ValueError("Unsupported CMake backend: " + selected)
        adapter = Path(__file__).with_name("build_system.py")
        adapter = adapter.resolve() if selected == "v2" else adapter.absolute()
        manifests, versions = [], []
        for name, root in components.items():
            manifest = root / "idf_component.yml"
            if manifest.exists():
                manifests.append(name)
                # Preserve the adapter's deliberately limited version projection.
                match = re.search(
                    r"^version:\s*[\"\']?([^\s\"\']+)", manifest.read_text(), re.M
                )
                if match:
                    versions.append((name, match[1]))
        context = EspIdfHarnessContext(
            selected,
            backend is not None,
            str(source),
            str(source / "link_metadata/capture.cmake"),
            str(source / "metadata.cmake"),
            str(adapter).replace("\\", "/"),
            tuple(components),
            tuple(manifests),
            tuple(versions),
            tee,
        )
        self._values = asdict(context)
        self._templates = EspIdfTemplates()

    def _write(self, relative, template, **values):
        destination = self.source / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            self._templates.render(template, **self._values, **values), encoding="utf-8"
        )

    def _write_sources(self, imported):
        self.source.mkdir()
        (self.source / "main").mkdir()
        for filename in ("probe.c", "probe.cpp", "probe.S"):
            (self.source / "main" / filename).touch()
        (self.source / "components").mkdir()
        if not imported:
            self._write(
                "components/bazel_application_base/CMakeLists.txt",
                "cmake/component.cmake.j2",
                role="base",
            )
        for index, path in enumerate(self.kconfig_roots):
            directory = "components/project_kconfig_" + str(index)
            self._write(
                directory + "/CMakeLists.txt",
                "cmake/component.cmake.j2",
                role="kconfig",
            )
            filename = "Kconfig" if self.kconfig_root_roles[index] == "component" else "Kconfig.projbuild"
            # CMake v2 discovers conventional filenames before registration.
            # Source the original file to preserve relative rsource paths.
            (self.source / directory / filename).write_text("rsource " + esp_idf_kconfig_quote(path) + "\n", encoding="utf-8")
        for name, root in self.components.items():
            (self.source / "components" / name).symlink_to(root)
        for original, relative in self.cmake_inputs.items():
            if not relative or Path(relative).is_absolute() or ".." in Path(relative).parts:
                raise ValueError("CMake input requires a project-relative path: " + relative)
            target = self.source / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists() or target.is_symlink():
                raise ValueError("CMake input collides with harness file: " + relative)
            target.symlink_to(Path(original).absolute())

    def write(self, imported):
        self._write_sources(imported)
        self._write("main/CMakeLists.txt", "cmake/component.cmake.j2", role="probe")
        self._write("link_metadata/capture.cmake", "cmake/link_capture.cmake.j2")
        self._write("CMakeLists.txt", "cmake/catalog.cmake.j2")
        if imported:
            self._write_imported()
        return self.source / ("bootloader_components" if imported else "components")

    def _write_imported(self):
        # The original bootloader enumerates this path for root selection.
        # It aliases the same explicit inventory; no second tree is maintained.
        (self.source / "bootloader_components").symlink_to("components", target_is_directory=True)
        # The SDK retains its project entry and original CMake hook boundaries.
        self._write("metadata.cmake", "cmake/project_metadata.cmake.j2")
        self._write("project-hook.cmake", "cmake/project_hook.cmake.j2")
