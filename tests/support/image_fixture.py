"""Materialize the declared image fixture for isolated SDK tests."""
from pathlib import Path
import json
import re

from tests.support.paths import esp_idf_module_root


def esp_idf_prepare_ram_image(destination, rules=None, version="6.1", chip="esp32c5", build_system="v1"):
    """Materialize the small RAM/flash consumer with explicit SDK/backend selections."""
    if build_system not in ("v1", "v2"):
        raise ValueError("RAM fixture requires an explicit v1/v2 build system")
    rules = Path(rules or esp_idf_module_root()).resolve()
    source = rules / "tests/fixtures/ram"
    if not source.is_dir():
        raise FileNotFoundError("Declared RAM fixture is missing: " + str(source))
    destination = Path(destination)
    for path in source.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(source)
        target = destination / str(relative).removesuffix(".tpl")
        target.parent.mkdir(parents=True, exist_ok=True)
        content = path.read_text().replace('"RULES_ROOT"', json.dumps(rules.as_posix()))
        if relative.name == "MODULE.bazel.tpl":
            content = content.replace('version = "6.1"', "version = " + json.dumps(version))
        elif relative.name == "BUILD.bazel.tpl":
            content = content.replace('chip = "esp32c5"', "chip = " + json.dumps(chip))
            content = content.replace('build_system = "v1"', "build_system = " + json.dumps(build_system))
        elif relative.as_posix() == "imported/CMakeLists.txt":
            content = content.replace('BUILD_SYSTEM "v1"', 'BUILD_SYSTEM "' + build_system + '"')
        target.write_text(content)
    return destination


def esp_idf_prepare_image(destination, rules=None, version=None, chip=None, build_system=None, manifest_probe=False,
                              legacy_drivers=False, bootloader_build_system=None):
    rules = Path(rules or esp_idf_module_root()).resolve()
    source = rules / "tests/fixtures/image"
    if not source.is_dir():
        raise FileNotFoundError("Declared image fixture is missing: " + str(source))
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for path in source.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(source)
        target = destination / str(relative).removesuffix(".tpl")
        target.parent.mkdir(parents=True, exist_ok=True)
        content = path.read_text().replace('"RULES_ROOT"', json.dumps(rules.as_posix()))
        target.write_text(content)

    if version is not None or chip is not None or build_system is not None:
        module = destination / "app/esp_idf.MODULE.bazel"
        content = module.read_text()
        if version is not None:
            content = content.replace('version = "6.1-beta1"', 'version = ' + json.dumps(version), 1)
        module.write_text(content)
        build = destination / "app/BUILD.bazel"
        content = build.read_text()
        if chip is not None:
            content = content.replace('chip = "esp32c5"', 'chip = ' + json.dumps(chip))
        if build_system is not None:
            content = content.replace('build_system = "v2"', 'build_system = ' + json.dumps(build_system))
        build.write_text(content)

    if bootloader_build_system:
        build = destination / "app/BUILD.bazel"
        content, count = re.subn(r'(esp_idf_config\(\n    name = "bootloader",[\s\S]*?build_system = ")[^"]*',
            lambda match: match[1] + bootloader_build_system, build.read_text(), count=1)
        if count != 1:
            raise ValueError("Missing explicit bootloader build-system declaration in the image fixture")
        build.write_text(content)

    if legacy_drivers:
        build = destination / "app/components/image/BUILD.bazel"
        build.write_text(build.read_text().replace('"@esp_idf_build//components:esp_driver_uart",', '"@esp_idf_build//components:driver",')
                         .replace('        "@esp_idf_build//components:esp_driver_usb_serial_jtag",\n', ''))

    if manifest_probe:
        # Exercise automatic source binding and local manifest interpretation.
        # The remaining catalog must stay outside the image action closure.
        build = destination / "app/components/image/BUILD.bazel"
        content = build.read_text()
        content = content.replace('    deps = [\n', '    deps = [\n        "@fixture_components//:components",\n', 1)
        build.write_text(content)
        component = destination / "app/catalog_probe"
        component.mkdir(exist_ok=True)
        (component / "BUILD.bazel").write_text('''package(default_visibility = ["//visibility:public"])
exports_files(["CMakeLists.txt", "idf_component.yml"])
filegroup(name="sources", srcs=glob(["**"]))
''')
        (component / "CMakeLists.txt").write_text('''idf_component_register(SRCS "catalog.c")
idf_component_get_property(esp_idf_catalog_version ${COMPONENT_NAME} COMPONENT_VERSION)
target_compile_definitions(${COMPONENT_LIB} PRIVATE ESP_IDF_CATALOG_COMPONENT_VERSION="${esp_idf_catalog_version}")
idf_component_optional_requires(PRIVATE unselected_probe)
''')
        (component / "include").mkdir(exist_ok=True)
        (component / "implementation").mkdir(exist_ok=True)
        (component / "include/catalog.h").write_text('#include "../implementation/number.c"\n')
        (component / "implementation/number.c").write_text('#define ESP_IDF_CATALOG_NUMBER 1\n')
        (component / "catalog.c").write_text('''#include "include/catalog.h"
_Static_assert(sizeof(ESP_IDF_CATALOG_COMPONENT_VERSION) == sizeof("1.2.3"), "manifest version lost");
int esp_idf_catalog_probe(void) { return ESP_IDF_CATALOG_NUMBER; }
''')
        (component / "idf_component.yml").write_text('''version: "1.2.3"
dependencies:
  idf: ">=5.0"
  freertos:
    version: "*"
    public: true
  log:
    version: "*"
    public: false
  esp_timer:
    version: "*"
    rules:
      - if: "target == esp32c6"
  esp_event:
    version: "*"
    public: true
    rules:
      - if: "$CONFIG{ESP_IDF_FIXTURE_OPTIONAL} == True"
''')
        unselected = destination / "app/unselected_probe"
        unselected.mkdir(exist_ok=True)
        (unselected / "BUILD.bazel").write_text('''package(default_visibility = ["//visibility:public"])
exports_files(["CMakeLists.txt"])
filegroup(name="sources", srcs=glob(["**"]))
''')
        (unselected / "CMakeLists.txt").write_text('''idf_component_register(SRCS "unselected.c")
target_compile_definitions(${COMPONENT_LIB} INTERFACE ESP_IDF_UNSELECTED_INTERFACE=1)
target_link_options(${COMPONENT_LIB} INTERFACE "-Wl,--require-defined=esp_idf_unselected_link_option")
''')
        (unselected / "unselected.c").write_text('#error "An unselected optional SDK component must never compile"\n')
        (destination / "app/idf_component.yml").write_text('dependencies:\n  catalog_probe: "1.2.3"\n')
        registration = destination / "app/esp_idf.MODULE.bazel"
        registration.write_text(registration.read_text() + '\ncomponents = use_extension("@rules_esp_idf//esp_idf:component_manager.bzl", "esp_idf_component_manager")\ncomponents.from_manifest(name="fixture_components", manifest="//app:idf_component.yml",sdk="@esp_idf_build//:sdk", provided_dependencies={"espressif/catalog_probe":"//app/catalog_probe:idf_component.yml"}' + ')\nuse_repo(components,"fixture_components")\n')
        application_build = destination / "app/BUILD.bazel"
        text = application_build.read_text()
        text = text.replace('"@rules_esp_idf//esp_idf:defs.bzl",', '"@rules_esp_idf//esp_idf:defs.bzl", "esp_idf_import_component",', 1)
        text = text.replace('exports_files([', 'exports_files([\n    "idf_component.yml",', 1)
        text = text.replace('esp_idf_project(\n', 'esp_idf_import_component(name="unselected_import", component_name="unselected_probe", cmake_lists="//app/unselected_probe:CMakeLists.txt", srcs=["//app/unselected_probe:sources"])\n\nesp_idf_project(\n', 1)
        text = text.replace('    deps = [":main"],', '    deps = [":main"],\n    imports = [":unselected_import"],')
        text = text.replace('    deps = [":minimal"],', '    deps = [":minimal"],\n    imports = [":unselected_import"],')
        application_build.write_text(text)
        minimal = destination / "app/BUILD.bazel"
        minimal.write_text(minimal.read_text().replace('        "@esp_idf_build//components:esp_driver_uart",',
            '        "@fixture_components//:components",\n        "@esp_idf_build//components:esp_driver_uart",', 1))
        application = destination / "app/components/image/image.cpp"
        application.write_text('''#ifdef ESP_IDF_UNSELECTED_INTERFACE
#error "Private optional SDK interfaces must not leak into application compilation"
#endif
''' + application.read_text())
