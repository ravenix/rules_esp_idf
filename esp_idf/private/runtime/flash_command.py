"""Local flash entry point; image preparation remains in the Bazel graph."""

import json
import os
from pathlib import Path, PurePosixPath


def esp_idf_flash_command(manifest, port, resolver=None):
    """Resolve a prepared package and use its explicitly bound operator port."""
    if not isinstance(port, str) or not port.strip():
        raise ValueError("Select a serial port with --@rules_esp_idf//tools:port=<port>")

    if resolver is None:
        from python.runfiles import runfiles

        resolver = runfiles.Create()
    if resolver is None:
        raise ValueError("Bazel runfiles environment is missing")

    def esp_idf_locate(key):
        path = resolver.Rlocation(key)
        if not path or not Path(path).is_file():
            raise FileNotFoundError("Missing image runfile: " + key)
        return path

    data = json.loads(Path(esp_idf_locate(manifest)).read_text(encoding="utf-8"))
    extra = data["extra_esptool_args"]
    command = [
        "--chip",
        extra["chip"],
        "--port",
        port,
        "--before",
        extra["before"].replace("_", "-"),
        "--after",
        extra["after"].replace("_", "-"),
    ]
    if not extra["stub"]:
        command.append("--no-stub")
    command += ["write-flash", *data["write_flash_args"]]
    root = PurePosixPath(manifest).parent
    for offset, filename in sorted(
        data["flash_files"].items(), key=lambda item: int(item[0], 0)
    ):
        command += [offset, esp_idf_locate(str(root / filename))]

    # Import only after arguments and all image files have been resolved.
    from esptool import main as esptool_main
    from esp_idf.private.runtime.runtime import esp_idf_esptool_arguments

    esptool_main(esp_idf_esptool_arguments(command))


def esp_idf_run_flash_command(arguments, resolver=None):
    """Validate the bound SDK snapshot before resolving or writing image."""
    if arguments:
        raise ValueError("Flash command accepts no program arguments; use --@rules_esp_idf//tools:port=<port>")
    port = os.environ.get("RULES_ESP_IDF_FLASH_PORT", "")
    if not port.strip():
        raise ValueError("Missing tools:port setting")
    from esp_idf.private.runtime.runtime import esp_idf_check_runtime

    if resolver is None:
        from python.runfiles import runfiles

        resolver = runfiles.Create()
    key = os.environ.get("RULES_ESP_IDF_FLASH_BINDING", "")
    path = resolver.Rlocation(key) if resolver and key else None
    if not path or not Path(path).is_file():
        raise ValueError("Missing flash package binding in runfiles")
    binding = json.loads(Path(path).read_text(encoding="utf-8"))
    if (
        not isinstance(binding, dict)
        or binding.get("schema") != 1
        or any(
            not isinstance(binding.get(key), str) or not binding[key]
            for key in ("manifest", "lock_runfile", "python_version")
        )
    ):
        raise ValueError("Invalid flash package binding")
    esp_idf_check_runtime(binding["lock_runfile"], binding["python_version"])
    esp_idf_flash_command(binding["manifest"], port, resolver=resolver)
