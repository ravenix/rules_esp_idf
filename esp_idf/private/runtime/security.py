"""Declared artifact transforms using the selected SDK's espsecure library."""

from importlib import metadata
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile

from esp_idf.private.common.serialization import esp_idf_file_digest, esp_idf_write_json


def esp_idf_secure(arguments):
    """Adapt the esptool 4/5 CLI vocabulary without implementing cryptography."""
    from espsecure import main

    arguments = list(arguments)
    if int(metadata.version("esptool").split(".", 1)[0]) < 5:
        # Origin: esptool 4 espsecure argparse command/option identities.
        # Rationale: adapt vocabulary only; payload paths keep their bytes.
        arguments = [arguments[0].replace("-", "_")] + ["--" + value[2:].replace("-", "_") if value.startswith("--") else value for value in arguments[1:]]
    try:
        main(arguments)
    except SystemExit as error:
        if error.code not in (0, None):
            raise ValueError("SDK security operation failed") from error


def esp_idf_security_plan(spec):
    """Project only security semantics; no private key or firmware bytes are read."""
    operation = "signature"
    bootloader_key_bits = None
    kind, version, scheme, key_bits = spec["kind"], spec.get("version"), None, None
    if kind in ("image", "table"):
        profile = json.loads(Path(spec["model"]).read_text())["profiles"]["build"]
        values = profile["config_values"]
        schemes = [(version, scheme) for name, version, scheme in (
            ("SECURE_SIGNED_APPS_ECDSA_SCHEME", 1, "ecdsa"),
            ("SECURE_SIGNED_APPS_RSA_SCHEME", 2, "rsa"),
            ("SECURE_SIGNED_APPS_ECDSA_V2_SCHEME", 2, "ecdsa"),
        ) if values.get(name) is True]
        if kind == "table" and not values.get("SECURE_SIGNED_APPS_ECDSA_SCHEME"):
            operation = "unsigned-table"
            schemes = [(1, "ecdsa")]
        if len(schemes) != 1:
            raise ValueError("Signed image requires exactly one SDK-selected signing scheme")
        version, scheme = schemes[0]
        # SDK choice symbols encode the selected ECDSA curve size. Preserve
        # the actual choice rather than guessing it from the chip/release.
        selected_bits = [int(name.removeprefix("SECURE_BOOT_ECDSA_KEY_LEN_").removesuffix("_BITS")) for name, enabled in values.items() if enabled is True and name.startswith("SECURE_BOOT_ECDSA_KEY_LEN_") and name.endswith("_BITS")]
        if len(selected_bits) > 1:
            raise ValueError("Ambiguous SDK ECDSA curve selection")
        key_bits = selected_bits[0] if selected_bits else None
        if profile["size_policy"]["type"] == "ram_application":
            raise ValueError("RAM application has no supported signing policy")
        if kind == "table" and version != 1:
            raise ValueError("Signed partition tables require the SDK V1 ECDSA policy")
        if kind == "image" and version == 1 and profile["size_policy"]["type"] == "flash_region":
            if not values.get("SECURE_BOOTLOADER_REFLASHABLE") or not values.get("IDF_TARGET_ESP32"):
                raise ValueError("Secure Boot V1 bootloader requires the SDK ESP32 reflashable policy")
            operation = "bootloader-digest"
            bootloader_key_bits = 192 if values.get("SECURE_BOOTLOADER_KEY_ENCODING_192BIT") else 256
            from esptool.targets.esp32 import ESP32ROM
            if profile["size_policy"]["offset"] != ESP32ROM.BOOTLOADER_FLASH_OFFSET:
                raise ValueError("V1 digest envelope differs from the SDK bootloader offset")
        if kind == "image" and version == 2 and profile["size_policy"]["type"] == "flash_region" and not values.get("SECURE_BOOT_V2_ENABLED"):
            raise ValueError("Bootloader signing requires an SDK Secure Boot V2 policy")
    if type(version) is not int or version not in (1, 2):
        raise ValueError("Signature version must be explicitly selected as 1 or 2")
    if spec.get("binding_version", version) != version:
        raise ValueError("Declared signing-key version differs from the selected artifact policy")
    if spec.get("skip_padding") and (kind != "data" or version != 2):
        raise ValueError("Signature skip_padding is supported only for explicit V2 data payloads")
    count = spec.get("signer_count", 1)
    if type(count) is not int or count < 1:
        raise ValueError("Signer count must be a positive integer")
    capacity = None
    if count > 1:
        if version != 2 or kind == "table" or operation != "signature":
            raise ValueError("Multiple signers require a native V2 signature policy")
        if spec.get("skip_padding"):
            raise ValueError("SDK signature appending requires aligned V2 payloads; skip_padding permits one signer")
        profile = json.loads(Path(spec["model"]).read_text())["profiles"]["build"]
        capacity = profile["config_values"].get("SOC_EFUSE_SECURE_BOOT_KEY_DIGESTS")
        from espsecure import SECTOR_SIZE, SIG_BLOCK_SIZE
        # Origin: selected SDK SoC Kconfig capability and espsecure wire layout.
        # Rationale: ESP32 supports one root even when the host codec fits three.
        if type(capacity) is not int or capacity < 1 or count > min(capacity, SECTOR_SIZE // SIG_BLOCK_SIZE):
            raise ValueError("Signer count exceeds the selected SDK/chip signature capacity")
        capacity = min(capacity, SECTOR_SIZE // SIG_BLOCK_SIZE)
    # Schema 1 is the module-owned security recipe/evidence wire protocol.
    recipe = dict(schema=1, kind=kind, version=version, skip_padding=spec.get("skip_padding", False),
                  sdk_identity=spec["sdk_identity"], release=spec["release"], chip=spec["chip"])
    if operation != "signature":
        recipe.update(operation=operation)
        if bootloader_key_bits:
            recipe["bootloader_key_bits"] = bootloader_key_bits
    if scheme:
        recipe.update(scheme=scheme, key_bits=key_bits)
    if count > 1:
        recipe.update(signer_count=count, max_signatures=capacity)
    esp_idf_write_json(spec["output"], recipe)
    if spec.get("routing"):
        # Origin: module-owned action-template selection protocol.
        # Rationale: policy is BUILD-owned; expansion observes only marker names,
        # never model JSON, and binds private Files only to a required sign spawn.
        routing = Path(spec["routing"])
        routing.mkdir(parents=True, exist_ok=True)
        (routing / ("unsigned" if operation == "unsigned-table" else "sign")).write_bytes(b"")


def esp_idf_read_security_recipe(spec):
    recipe = json.loads(Path(spec["recipe"]).read_text())
    if type(recipe.get("schema")) is not int or recipe["schema"] != 1 or type(recipe.get("version")) is not int or recipe["version"] not in (1, 2) or recipe.get("kind") not in ("image", "data", "table"):
        raise ValueError("Unsupported security artifact recipe")
    operation = recipe.get("operation", "signature")
    if (operation not in ("signature", "bootloader-digest", "unsigned-table")
            or (operation == "bootloader-digest" and (recipe["kind"] != "image" or recipe["version"] != 1))
            or (operation == "unsigned-table" and (recipe["kind"] != "table" or recipe["version"] != 1))
            or (recipe["kind"] == "table" and recipe["version"] != 1)):
        raise ValueError("Unsupported security operation/artifact binding")
    return recipe


def _esp_idf_security_paths(spec, fields):
    """SDK CLI operands must stay operands even for dash-prefixed source names."""
    return dict(spec, **{name: str(Path(spec[name]).absolute()) for name in fields})


def esp_idf_sign(spec):
    spec = _esp_idf_security_paths(spec, ("source", "key", "output", "public_key"))
    recipe = esp_idf_read_security_recipe(spec)
    if spec.get("append") and (recipe["version"] != 2 or recipe.get("operation") or recipe.get("skip_padding")):
        raise ValueError("Signature appending requires a supported aligned V2 signature recipe")
    if not Path(spec["source"]).stat().st_size:
        raise ValueError("Cannot sign an empty payload")
    for field in ("output", "public_key"):
        Path(spec[field]).parent.mkdir(parents=True, exist_ok=True)
    if recipe.get("operation") == "unsigned-table":
        shutil.copyfile(spec["source"], spec["output"])
        Path(spec["public_key"]).write_bytes(b"")
        return
    version = str(recipe["version"])
    esp_idf_secure(["extract-public-key", "--version", version, "--keyfile", spec["key"], spec["public_key"]])
    if recipe.get("scheme") and recipe["version"] == 2:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec, rsa

        public = serialization.load_pem_public_key(Path(spec["public_key"]).read_bytes())
        expected = rsa.RSAPublicKey if recipe["scheme"] == "rsa" else ec.EllipticCurvePublicKey
        if not isinstance(public, expected) or (recipe.get("key_bits") and public.key_size != recipe["key_bits"]):
            raise ValueError("Signing key does not match the SDK-selected scheme/curve")
    if recipe.get("operation") == "bootloader-digest":
        with tempfile.TemporaryDirectory(prefix="esp-idf-v1-digest-", dir=Path(spec["output"]).parent) as temporary:
            hardware_key = str(Path(temporary) / "hardware.key")
            esp_idf_secure(["digest-private-key", "--keylen", str(recipe["bootloader_key_bits"]), "--keyfile", spec["key"], hardware_key])
            esp_idf_secure(["digest-secure-bootloader", "--keyfile", hardware_key, "-o", spec["output"], spec["source"]])
        return
    esp_idf_secure(["sign-data", "--version", version, "--keyfile", spec["key"],
                    *(["--append-signatures"] if spec.get("append") else []),
                    *(["--skip-padding"] if recipe["skip_padding"] else []), "-o", spec["output"], spec["source"]])


def esp_idf_extract_public_key(spec):
    spec = _esp_idf_security_paths(spec, ("key", "output"))
    if type(spec.get("version")) is not int or spec["version"] not in (1, 2):
        raise ValueError("Public key extraction requires an explicit signature version")
    Path(spec["output"]).parent.mkdir(parents=True, exist_ok=True)
    esp_idf_secure(["extract-public-key", "--version", str(spec["version"]), "--keyfile", spec["key"], spec["output"]])


def esp_idf_verify_signed(spec):
    spec = _esp_idf_security_paths(spec, ("source", "signed", "public_key", "output", "evidence"))
    recipe = esp_idf_read_security_recipe(spec)
    if recipe.get("operation") == "bootloader-digest":
        from esptool.bin_image import ESP32FirmwareImage
        from esptool.targets.esp32 import ESP32ROM
        # Origin: espsecure digest-secure-bootloader's ESP32 ROM envelope.
        # Rationale: this is a symmetric digest, not a publicly verifiable signature.
        # Validate SDK-parsed image semantics; trust the SDK generation action for
        # the keyed digest. Never claim public verification of the digest itself.
        original = ESP32FirmwareImage(io.BytesIO(Path(spec["source"]).read_bytes()))
        envelope = Path(spec["signed"]).read_bytes()
        embedded = ESP32FirmwareImage(io.BytesIO(envelope[ESP32ROM.BOOTLOADER_FLASH_OFFSET:]))
        if ((original.entrypoint, original.flash_mode, original.flash_size_freq,
             [(part.addr, part.data) for part in original.segments]) !=
            (embedded.entrypoint, embedded.flash_mode, embedded.flash_size_freq,
             [(part.addr, part.data) for part in embedded.segments])):
            raise ValueError("SDK V1 digest envelope changes the original bootloader")
    elif not Path(spec["signed"]).read_bytes().startswith(Path(spec["source"]).read_bytes()):
        raise ValueError("Signed payload does not preserve its original input")
    public_keys = [str(Path(key).absolute()) for key in spec.get("public_keys", [spec["public_key"]])]
    hashes = [esp_idf_file_digest(key) for key in public_keys]
    if len(hashes) != recipe.get("signer_count", 1) or len(set(hashes)) != len(hashes) or public_keys[0] != spec["public_key"]:
        raise ValueError("Required signer keys are missing, duplicated or differently ordered")
    if recipe.get("operation") not in ("bootloader-digest", "unsigned-table"):
        if recipe["version"] == 2:
            from espsecure import SECTOR_SIZE, SIG_BLOCK_SIZE, validate_signature_block
            original, signed = Path(spec["source"]).read_bytes(), Path(spec["signed"]).read_bytes()
            # Origin: espsecure's native V2 padding and signature-sector format.
            # Rationale: only SDK padding and the declared signature sector may
            # follow the original payload, including during signature appending.
            padding = 0 if recipe["skip_padding"] else (-len(original)) % SECTOR_SIZE
            if len(signed) != len(original) + padding + SECTOR_SIZE or signed[:len(original) + padding] != original + b"\xff" * padding:
                raise ValueError("Signed payload differs from the original plus SDK padding")
            count = sum(validate_signature_block(signed, index) is not None for index in range(SECTOR_SIZE // SIG_BLOCK_SIZE))
            if count != len(public_keys):
                raise ValueError("SDK signature blocks differ from the required signer set")
        for key in public_keys:
            esp_idf_secure(["verify-signature", "--version", str(recipe["version"]), "--keyfile", key,
                        *(["--skip-padding"] if recipe["skip_padding"] else []), spec["signed"]])
    Path(spec["output"]).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(spec["signed"], spec["output"])
    evidence = dict(recipe, source_sha256=esp_idf_file_digest(spec["source"]),
        binary_sha256=esp_idf_file_digest(spec["output"]), public_key_sha256=hashes[0])
    if len(hashes) > 1:
        evidence["public_keys_sha256"] = hashes
    esp_idf_write_json(spec["evidence"], evidence)


def esp_idf_verify_table(spec):
    """Publish regular table Files after optional template-owned SDK signing."""
    recipe = esp_idf_read_security_recipe(spec)
    if recipe["kind"] != "table":
        raise ValueError("Table verification requires an explicit table recipe")
    directory = Path(spec["signed_directory"])
    public = Path(spec["public_key"])
    public.parent.mkdir(parents=True, exist_ok=True)
    if recipe.get("operation") == "unsigned-table":
        # Origin: an expanded Bazel template may select no signed children.
        # Rationale: unsigned policy consumes only the declared raw source;
        # never inspect stale physical children from an earlier signed selection.
        public.write_bytes(b"")
        esp_idf_verify_signed(dict(spec, signed=spec["source"]))
    else:
        source_public = directory / "public_key.bin"
        esp_idf_verify_signed(dict(spec, signed=str(directory / "signed.bin"), public_key=str(source_public)))
        shutil.copyfile(source_public, public)


def esp_idf_main():
    operation = sys.argv[1]
    if operation == "table-sign":
        # Origin: entry, operation, then five declared File operands below.
        # Rationale: validate the expansion protocol before any SDK operation.
        if len(sys.argv) != 7:
            raise ValueError("Invalid table-sign File operands")
        esp_idf_sign(dict(zip(("recipe", "source", "key", "output", "public_key"), sys.argv[2:])))
        return
    spec = json.loads(Path(sys.argv[2]).read_text())
    {"plan": esp_idf_security_plan, "sign": esp_idf_sign, "verify": esp_idf_verify_signed, "verify-table": esp_idf_verify_table, "extract": esp_idf_extract_public_key}[operation](spec)
