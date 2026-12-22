"""Hermetic adapters for upstream ESP-IDF generators.

Every build operation receives explicit paths in a JSON action specification.
The BUILD configure adapter invokes configure-only CMake. No operation builds
through Ninja or idf.py, invokes nested Bazel/Git, or installs external packages.
"""

from __future__ import annotations

import contextlib
import json
import os
import runpy
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from esp_idf.private.common.serialization import esp_idf_digest

if __package__:
    from .runtime import esp_idf_esptool_arguments
else:  # Direct adapter invocation.
    from runtime import esp_idf_esptool_arguments


@contextlib.contextmanager
def _esp_idf_arguments(arguments):
    original = sys.argv
    sys.argv = arguments
    try:
        yield
    except SystemExit as exc:
        if exc.code not in (None, 0):
            raise RuntimeError(
                f"Generator {arguments[0]} exited with {exc.code}"
            ) from exc
    finally:
        sys.argv = original


def _esp_idf_script(script, arguments):
    original = sys.path[:]
    sys.path.insert(0, str(Path(script).parent))
    try:
        with _esp_idf_arguments([script, *arguments]):
            runpy.run_path(script, run_name="__main__")
    finally:
        sys.path[:] = original


def _esp_idf_module(module, arguments):
    with _esp_idf_arguments([module, *arguments]):
        runpy.run_module(module, run_name="__main__", alter_sys=True)


@contextlib.contextmanager
def _esp_idf_kconfig_environment_file(path):
    environment = json.loads(Path(path).read_text(encoding="utf-8"))
    # IDF also uses this variable in rsource statements, where a relative value
    # would be prefixed with the including component's directory. Bind it to
    # this action's execroot without resolving sandbox input symlinks. Persist
    # only relative paths: ldgen may run in a different sandbox or on a worker.
    environment["IDF_PATH"] = os.path.abspath(environment["IDF_PATH"])
    with tempfile.TemporaryDirectory(prefix="esp-idf-kconfig-env-") as temporary:
        runtime_path = Path(temporary) / "config.env"
        runtime_path.write_text(
            json.dumps(environment, sort_keys=True), encoding="utf-8"
        )
        yield str(runtime_path)


def _esp_idf_config_environment(spec):
    environment = spec["environment"]
    environment.setdefault("IDF_BUILD_V2", "y")
    if "IDF_VERSION" in environment:
        environment["IDF_INIT_VERSION"] = environment["IDF_VERSION"]
    for key, output in spec["source_lists"].items():
        values = environment.get(key, "")
        Path(output).write_text(
            "".join(f'source "{value}"\n' for value in values.split(";") if value),
            encoding="utf-8",
        )
        environment[key + "_SOURCE_FILE"] = output
    Path(spec["env"]).write_text(
        json.dumps(environment, sort_keys=True), encoding="utf-8"
    )
    os.environ.update(environment)


def _esp_idf_config(spec):
    _esp_idf_config_environment(spec)
    config = Path(spec["sdkconfig"])
    arguments = [
        "--kconfig",
        spec["roots"]["$IDF"] + "/Kconfig",
        "--sdkconfig-rename",
        spec["roots"]["$IDF"] + "/sdkconfig.rename",
        "--config",
        str(config),
        "--list-separator",
        "semicolon",
        "--output",
        "config",
        str(config),
        "--output",
        "header",
        spec["header"],
        "--output",
        "json",
        spec["json"],
    ]
    for defaults in spec["defaults"]:
        arguments += ["--defaults", defaults]
    with _esp_idf_kconfig_environment_file(spec["env"]) as environment_file:
        if spec.get("script"):
            _esp_idf_script(
                spec["script"], [*arguments, "--env-file", environment_file]
            )
        else:
            _esp_idf_module("kconfgen", [*arguments, "--env-file", environment_file])
    resolved = json.loads(Path(spec["json"]).read_text(encoding="utf-8"))
    digest = esp_idf_digest(resolved)
    if digest != spec["contract"]:
        raise ValueError(
            "Resolved Kconfig differs from the reviewed SDK source/link profile: "
            f"expected {spec['contract']}, got {digest}. Review the affected source "
            "sets, compile options and linker settings in the generated "
            "SDK repository's data.bzl."
        )


def _esp_idf_preprocess(spec):
    result = subprocess.run(
        [
            spec["compiler"],
            "-C",
            "-P",
            "-x",
            "c",
            "-E",
            *("-I" + value for value in spec["includes"]),
            spec["source"],
        ],
        check=True,
        stdout=subprocess.PIPE,
    )
    Path(spec["output"]).write_bytes(result.stdout.replace(b"\\n", b"\n"))


def _esp_idf_linker(spec):
    # The upstream tool writes fingerprints/cache files. Keep these action-local;
    # the final linker script is the only shared Bazel output of this operation.
    with (
        tempfile.TemporaryDirectory(prefix="esp-idf-ldgen-") as temporary,
        _esp_idf_kconfig_environment_file(spec["env"]) as environment_file,
    ):
        libraries = Path(temporary) / "libraries"
        libraries.write_text("\n".join(spec["libraries"]) + "\n", encoding="utf-8")
        build_v2 = json.loads(Path(environment_file).read_text()).get(
            "IDF_BUILD_V2", "y"
        )
        _esp_idf_script(
            spec["script"],
            [
                "--config",
                spec["config"],
                "--fragments-list",
                ";".join(spec["fragments"]),
                "--input",
                spec["template"],
                "--output",
                str(Path(temporary) / "sections.ld"),
                "--kconfig",
                spec["sdk"] + "/Kconfig",
                "--env-file",
                environment_file,
                *(["--env", "IDF_BUILD_V2=" + build_v2] if build_v2 else []),
                "--libraries-file",
                str(libraries),
                "--objdump",
                spec["objdump"],
            ],
        )
        shutil.copyfile(Path(temporary) / "sections.ld", spec["output"])


def esp_idf_embedded_symbols(name):
    """Return the SDK-compatible aliases shared by generation and collision checks."""
    if (
        not name
        or name.startswith("/")
        or ".." in name.split("/")
        or "\\" in name
        or ":" in name
    ):
        raise ValueError("Embedded resource requires a relative logical name")
    binary = re.sub(r"[^a-zA-Z0-9_]", "_", name)
    symbol = "_" + binary if binary[0].isdigit() else binary
    return (
        symbol,
        "_binary_" + binary + "_start",
        "_binary_" + binary + "_end",
        symbol + "_length",
    )


def _esp_idf_embed(spec):
    """Emit deterministic native assembly for every embedded producer."""
    from esp_idf.private.importer.rendering import EspIdfTemplates

    symbol, start, _, _ = esp_idf_embedded_symbols(spec["logical_name"])
    binary = start[len("_binary_") : -len("_start")]
    payload = Path(spec["source"]).read_bytes()
    assembly = EspIdfTemplates().render(
        "asm/embedded.S.j2",
        symbol=symbol,
        binary_symbol=binary,
        length=len(payload),
        payload=payload + (b"\0" if spec["text"] else b""),
    )
    target = Path(spec["output"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(assembly, encoding="utf-8", newline="\n")


def _esp_idf_partition_module(sdk):
    return runpy.run_path(sdk + "/components/partition_table/gen_esp32part.py")


def _esp_idf_image(spec):
    arguments = [*spec["arguments"], "-o", spec["output"], spec["elf"]]
    _esp_idf_module("esptool", esp_idf_esptool_arguments(arguments))


def esp_idf_main():
    operation = sys.argv[1]
    # Operation strings are a stable wire protocol for complete legacy toolsets.
    if operation.startswith("esp_idf_"):
        operation = operation[len("esp_idf_") :]
    if operation in ("build_unit", "build_archive", "build_generator"):
        from .entry import esp_idf_main as esp_idf_entry_main

        esp_idf_entry_main()
        return
    spec = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    for value in spec.values():
        if isinstance(value, str) and value.startswith("bazel-out/"):
            Path(value).parent.mkdir(parents=True, exist_ok=True)
    if operation == "build_publication":
        from .publication import esp_idf_publication_action

        esp_idf_publication_action(spec)
        return
    if operation == "build_embed":
        _esp_idf_embed(spec)
        return
    if operation in ("build_link_plan", "build_link_outputs"):
        from .linking import esp_idf_link_plan_action, esp_idf_link_outputs_action

        {"build_link_plan": esp_idf_link_plan_action, "build_link_outputs": esp_idf_link_outputs_action}[operation](spec)
        return
    if operation == "build_source_index":
        from .source_index import esp_idf_source_index_action

        esp_idf_source_index_action(spec)
        return
    if operation.startswith("build_"):
        from .build import (
            esp_idf_artifact_action,
            esp_idf_configure_action,
            esp_idf_generator_plan_action,
            esp_idf_link_action,
            esp_idf_plan_action,
        )

        {
            "build_configure": esp_idf_configure_action,
            "build_plan": esp_idf_plan_action,
            "build_generator_plan": esp_idf_generator_plan_action,
            "build_link": esp_idf_link_action,
            "build_artifact": esp_idf_artifact_action,
        }[operation](spec)
        return
    {
        "config": _esp_idf_config,
        "preprocess": _esp_idf_preprocess,
        "linker": _esp_idf_linker,
        "image": _esp_idf_image,
    }[operation](spec)


if __name__ == "__main__":
    esp_idf_main()
