"""Strict, process-local Jinja rendering of declared source templates."""

from pathlib import Path, PurePosixPath

from esp_idf.private.common.quoting import esp_idf_cmake_quote


# Origin: importer/templates and its BUILD.bazel declared template data.
# Rationale: Explicit render entry points prevent arbitrary path/template discovery.
ESP_IDF_TEMPLATE_NAMES = frozenset(
    {
        "cmake/catalog.cmake.j2",
        "cmake/project_hook.cmake.j2",
        "cmake/project_metadata.cmake.j2",
        "cmake/component.cmake.j2",
        "cmake/component_requirements.cmake.j2",
        "cmake/link_capture.cmake.j2",
        "cmake/toolchain.cmake.j2",
        "cmake/tee_external.cmake.j2",
        "cmake/tee_python.cmd.j2",
        "cmake/tee_services.cmake.j2",
        "asm/embedded.S.j2",
    }
)


class EspIdfTemplates:
    """Own one environment per operation, with no persistent bytecode cache."""

    def __init__(self):
        from jinja2 import Environment, FileSystemLoader, StrictUndefined

        self._environment = Environment(
            loader=FileSystemLoader(Path(__file__).parent / "templates"),
            undefined=StrictUndefined,
            autoescape=False,
            auto_reload=False,
            trim_blocks=True,
            lstrip_blocks=True,
            keep_trailing_newline=True,
            newline_sequence="\n",
            bytecode_cache=None,
        )
        self._environment.filters["cmake_quote"] = esp_idf_cmake_quote

    def render(self, name, **values):
        if str(PurePosixPath(name)) != name or name not in ESP_IDF_TEMPLATE_NAMES:
            raise ValueError("Template must be a declared source: " + name)
        return self._environment.get_template(name).render(**values)
