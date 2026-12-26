"""Local flash entry point; image preparation remains in the Bazel graph."""

import json
import os
from pathlib import Path, PurePosixPath


def esp_idf_flash_command(manifest, port, resolver=None, encrypted=False, provision=False):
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
    provisioning = data.get("security_provisioning")
    if provisioning or provision:
        from esp_idf.private.runtime.provision_policy import esp_idf_check_provisioning_files
        provisioning = esp_idf_check_provisioning_files(manifest, data, resolver)
        if (provisioning["workflow"] == "bootstrap") != provision or (provision and encrypted):
            raise ValueError("One-time V1 bootstrap requires the dedicated provision-v1 command")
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
    policy = None
    if encrypted:
        from esp_idf.private.runtime.encryption_policy import esp_idf_encryption_policy
        policy = esp_idf_encryption_policy(data)
        if policy["mode"] != "development":
            raise ValueError("Encrypted download requires the SDK development policy")
    root = PurePosixPath(manifest).parent
    plain_files, encrypted_files = [], []
    for offset, filename in sorted(
        data["flash_files"].items(), key=lambda item: int(item[0], 0)
    ):
        path = esp_idf_locate(str(root / filename))
        if policy:
            from esp_idf.private.common.serialization import esp_idf_file_digest
            if esp_idf_file_digest(path) != policy["sha256"][offset]:
                raise ValueError("Flash input differs from its checked package")
        destination = encrypted_files if policy and offset in policy["encrypt_offsets"] else plain_files
        destination += [offset, path]
    command += plain_files
    if encrypted_files:
        command += ["--encrypt-files", *encrypted_files]

    # Import only after arguments and all image files have been resolved.
    from esptool import main as esptool_main
    from esp_idf.private.runtime.runtime import esp_idf_esptool_arguments

    arguments = esp_idf_esptool_arguments(command)
    if provisioning:
        from esp_idf.private.runtime.provision_policy import esp_idf_preflight_v1_device
        with esp_idf_preflight_v1_device(port, provision, bool(data.get("flash_encryption"))) as esp:
            esptool_main(arguments, esp=esp)
    else:
        esptool_main(arguments)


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
    esp_idf_flash_command(binding["manifest"], port, resolver=resolver, encrypted=os.environ.get("RULES_ESP_IDF_ENCRYPTED_FLASH") == "1")
