"""Operator-only offline encryption of a checked plaintext flash package."""

import argparse
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import tempfile


from esp_idf.private.common.serialization import esp_idf_file_digest, esp_idf_write_json
from esp_idf.private.runtime.encryption_policy import esp_idf_encryption_policy


def esp_idf_encrypt_package(manifest, key, output, resolver):
    """Use the selected SDK espsecure implementation; key stays outside Bazel."""
    from esp_idf.private.runtime.security import esp_idf_secure

    manifest_path = resolver.Rlocation(manifest)
    if not manifest_path or not Path(manifest_path).is_file():
        raise ValueError("Missing encryption package manifest")
    data = json.loads(Path(manifest_path).read_text())
    policy = esp_idf_encryption_policy(data)
    if not key.is_file() or output.exists():
        raise ValueError("Provide an existing operator key and a new output directory")
    if policy["key_source"] != "efuses" or key.stat().st_size not in policy["key_bytes"]:
        raise ValueError("Operator key does not match the SDK eFuse encryption encoding")
    sources = []
    for offset, filename in sorted(data["flash_files"].items(), key=lambda item: int(item[0], 0)):
        if not filename or PurePosixPath(filename).is_absolute() or any(part in ("", ".", "..") for part in filename.split("/")) or "\\" in filename or ":" in filename:
            raise ValueError("Invalid deployment filename")
        source = resolver.Rlocation(str(PurePosixPath(manifest).parent / filename))
        if not source or not Path(source).is_file():
            raise ValueError("Missing encryption input: " + filename)
        if esp_idf_file_digest(source) != policy["sha256"][offset]:
            raise ValueError("Encryption input differs from its checked package")
        sources.append((offset, filename, source))
    output.parent.mkdir(parents=True, exist_ok=True)
    # Publish only a complete deployment. No key copy/hash/path enters metadata.
    with tempfile.TemporaryDirectory(prefix=".esp-idf-encrypt-", dir=output.parent) as temporary:
        staging = Path(temporary) / "deployment"
        staging.mkdir()
        for offset, filename, source in sources:
            destination = staging / filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            if offset in policy["encrypt_offsets"]:
                esp_idf_secure(["encrypt-flash-data", *(["--aes-xts"] if policy["scheme"] == "aes-xts" else []),
                                "--keyfile", str(key), "--address", offset, "-o", str(destination), source])
            else:
                shutil.copyfile(source, destination)
            if not 0 < destination.stat().st_size <= policy["limits"][offset]:
                raise ValueError("Encrypted deployment exceeds its checked flash region")
        data["flash_encryption"] = dict(policy, state="ciphertext")
        data["flash_encryption"]["sha256"] = {offset: esp_idf_file_digest(staging / filename) for offset, filename, _ in sources}
        esp_idf_write_json(staging / "flasher_args.json", data)
        staging.rename(output)


def esp_idf_run_encrypt_command(arguments, resolver=None):
    parser = argparse.ArgumentParser(description="Offline encrypt a checked package using an operator-local key")
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args(arguments)
    if resolver is None:
        from python.runfiles import runfiles
        resolver = runfiles.Create()
    path = resolver.Rlocation(os.environ.get("RULES_ESP_IDF_FLASH_BINDING", "")) if resolver else None
    if not path or not Path(path).is_file():
        raise ValueError("Missing encryption package binding")
    binding = json.loads(Path(path).read_text())
    if binding.get("schema") != 1 or any(not isinstance(binding.get(key), str) or not binding[key] for key in ("manifest", "lock_runfile", "python_version")):
        raise ValueError("Invalid encryption package binding")
    from esp_idf.private.runtime.runtime import esp_idf_check_runtime
    esp_idf_check_runtime(binding["lock_runfile"], binding["python_version"])
    esp_idf_encrypt_package(binding["manifest"], options.key.absolute(), options.output.absolute(), resolver)
