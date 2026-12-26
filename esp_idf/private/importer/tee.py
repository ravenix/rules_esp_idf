"""Explicit ESP-TEE configuration and SDK-generated interface snapshots."""

import ast
import json
import os
from pathlib import Path
import subprocess
import sys

from esp_idf.private.common.serialization import esp_idf_digest, esp_idf_file_digest


def _esp_idf_validate_tee_libc(values):
    libc = [name for name in ("NEWLIB", "PICOLIBC") if values.get("SECURE_TEE_LIBC_" + name)]
    if len(libc) > 1 or (libc and not values.get("LIBC_" + libc[0])):
        raise ValueError("TEE config must independently select its SDK secure libc in its own defaults")


def esp_idf_tee_service_roots(profile, binding):
    """Select explicit services present in the native executable's link graph."""
    for name in (binding or {}).get("service_components", []):
        node = profile["sdk_components"].get(name)
        if node and node["archive"] in profile["link"] and name not in profile["default_roots"]:
            profile["default_roots"].append(name)


def esp_idf_prepare_tee(session):
    binding = session.config.get("tee")
    if not binding:
        return
    sdk = session.roots["$IDF"]
    entry = sdk / "components/esp_tee/subproject"
    if not (entry / "CMakeLists.txt").is_file():
        raise ValueError("Selected SDK has no ESP-TEE subproject")
    mode = binding["mode"]
    if mode == "secure" and (session.source.resolve() != entry.resolve() or session.backend.name != "v1"):
        raise ValueError("Secure TEE config requires the selected SDK TEE project and its v1 backend")
    parser = sdk / "components/esp_tee/scripts/secure_service_yml_parser.py"
    # The SDK invokes this parser as literal `python`. Keep CMake's native
    # execute_process untouched and select the already bound worker interpreter.
    python_directory = session.work / "tee-python"
    python_directory.mkdir()
    if os.name == "nt":
        (python_directory / "python.cmd").write_text(session.templates.render("cmake/tee_python.cmd.j2", python=sys.executable))
    else:
        (python_directory / "python").symlink_to(sys.executable)
    session.env["PATH"] = str(python_directory) + os.pathsep + session.env["PATH"]
    session.env["PYTHONPATH"] = os.pathsep.join(str(Path(path).absolute()) for path in sys.path if path)
    hook = session.roots["$PROJECT"] / "tee-binding.cmake"
    session.cmd_tee.append("-DESP_IDF_TEE_BINDING=" + str(hook))
    # Imported projects enumerate their own components, not the synthetic
    # harness. Bind each selected manual/managed component alias explicitly.
    session.cmd_tee.append("-DEXTRA_COMPONENT_DIRS=" + ";".join(
        str(session.component_view / name) for name in sorted(session.components)))
    # Only the selected SDK TEE ExternalProject becomes an explicit image binding.
    if mode == "application":
        wrapper = session.roots["$PROJECT"] / "tee-external.cmake"
        wrapper.write_text(session.templates.render("cmake/tee_external.cmake.j2", entry=str(entry), components=binding.get("service_components", []), directories=[str(session.component_view / name) for name in binding.get("service_components", [])]))
        session.cmd_tee.append("-DESP_IDF_TEE_EXTERNAL=" + str(wrapper))
    yaml = binding.get("service_yaml", [])
    components = binding.get("service_components", [])
    missing = [name for name in components if name not in session.components]
    if missing:
        raise ValueError("TEE service components must be explicitly imported: " + ', '.join(missing))
    directories = [str(session.component_view / name) for name in components]
    hook.write_text(session.templates.render("cmake/tee_services.cmake.j2", yaml=yaml, components=components, directories=directories, mode=mode))
    if mode == "secure":
        values = json.loads((session.build / "config/sdkconfig.json").read_text())
        if not values.get("SECURE_ENABLE_TEE"):
            raise ValueError("Secure TEE config requires SECURE_ENABLE_TEE in its own defaults")
        _esp_idf_validate_tee_libc(values)
        headers = session.build / "secure_service_headers"
        headers.mkdir()
        parser = sdk / "components/esp_tee/scripts/secure_service_yml_parser.py"
        excludes = []
        for symbol, family in (("SECURE_TEE_EXT_FLASH_MEMPROT_SPI1", "flash_protection_spi1"), ("SECURE_TEE_ATTESTATION", "attestation")):
            if not values.get(symbol):
                excludes.append(family)
        subprocess.run([sys.executable, str(parser), "--sec_srv", str(sdk / "components/esp_tee/scripts" / session.args.chip / "sec_srv_tbl_default.yml"), *yaml,
                        "--exclude", *excludes], cwd=headers, env=session.env, check=True)
        session.cmd_tee += ["-DSECURE_SERVICE_HEADERS_DIR=" + str(headers), "-DPARTITION_TABLE_BIN_PATH=" + binding["partition_table"]]
        if components:
            session.cmd_tee += ["-DCUSTOM_SECURE_SERVICE_COMPONENT=" + ';'.join(components),
                                "-DCUSTOM_SECURE_SERVICE_COMPONENT_DIR=" + ';'.join(directories)]


def esp_idf_tee_snapshot(session):
    values = json.loads((session.build / "config/sdkconfig.json").read_text())
    binding = session.config.get("tee")
    if not binding and session.source.resolve() == (session.roots["$IDF"] / "components/bootloader/subproject").resolve():
        return
    if values.get("SECURE_ENABLE_TEE") and not binding:
        raise ValueError("SDK TEE requires an explicit application or secure tee_mode binding")
    if not binding:
        return
    if not values.get("SECURE_ENABLE_TEE"):
        raise ValueError("TEE binding requires the SDK TEE configuration")
    if binding["mode"] == "secure":
        _esp_idf_validate_tee_libc(values)
        directory = session.build / "secure_service_headers"
    else:
        directory = Path((session.build / "esp-idf-tee-headers.path").read_text().strip())
        if not directory.is_absolute() or not directory.is_relative_to(session.build):
            raise ValueError("SDK TEE interface directory must belong to its configuration")
    # Origin: the selected SDK parser's OUTPUT_HEADERS output contract.
    # Rationale: accept only its declared generated interfaces, never arbitrary
    # Configure outputs discovered by walking the build tree.
    parser = session.roots["$IDF"] / "components/esp_tee/scripts/secure_service_yml_parser.py"
    assignments = [node for node in ast.parse(parser.read_text()).body if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == "OUTPUT_HEADERS" for target in node.targets)]
    if len(assignments) != 1:
        raise ValueError("Unsupported SDK TEE interface output contract")
    names = ast.literal_eval(assignments[0].value)
    if not isinstance(names, list) or not names or any(not isinstance(name, str) or not name or Path(name).name != name or name in (".", "..") or "\\" in name for name in names) or len(set(names)) != len(names):
        raise ValueError("Invalid SDK TEE interface output names")
    outputs = [directory / name for name in names]
    if any(not path.is_file() or not path.resolve().is_relative_to(session.build.resolve()) for path in outputs):
        raise ValueError("SDK TEE did not generate its declared secure service interfaces")
    session.paths.configure_files = {session.paths.normalize(str(path)): path.read_text() for path in outputs}
    interfaces = {Path(logical).name: content for logical, content in session.paths.configure_files.items()}
    if len(interfaces) != len(session.paths.configure_files):
        raise ValueError("Ambiguous SDK TEE interface output names")
    session.paths.tee = dict(mode=binding["mode"], interface_sha256=esp_idf_digest(interfaces))
    if binding["mode"] == "secure":
        session.paths.tee["partition_table_sha256"] = esp_idf_file_digest(binding["partition_table"])
