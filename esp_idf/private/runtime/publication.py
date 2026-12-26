"""Context-bound partition tables, checked named partitions and flash packages."""

import json
from pathlib import Path, PurePosixPath
import shutil

from esp_idf.private.common.paths import esp_idf_expand

from esp_idf.private.common.serialization import esp_idf_write_json, esp_idf_file_digest

from . import tools

# Origin: SDK config/sdkconfig.json flash/placement keys.
# Rationale: Schema-3 layout compatibility projects physical settings, not all config values.
_ESP_IDF_FLASH_KEYS = (
    "IDF_TARGET", "BOOTLOADER_OFFSET_IN_FLASH", "PARTITION_TABLE_OFFSET",
    "ESPTOOLPY_FLASHSIZE", "ESPTOOLPY_FLASHMODE", "ESPTOOLPY_FLASHFREQ",
)

# Origin: gen_esp32part.py TYPES / esp_partition_type_t, also schema-3 wire IDs.
# Rationale: older SDK parsers lack the two system types; descriptors still need
# stable synthetic primary entries. Validate newer SDK enum values before use.
_ESP_IDF_PARTITION_TYPES = dict(app=0, data=1, bootloader=2, partition_table=3)


def _esp_idf_read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _esp_idf_flash_profile(model):
    profile = model["profiles"]["build"]
    if profile["size_policy"]["type"] == "ram_application":
        raise ValueError("RAM application has no flash partition placement")
    return profile


def _esp_idf_layouts(model):
    layouts = [item for item in model["profiles"]["build"].get("artifacts", []) if item["role"] == "layout"]
    if len(layouts) > 1:
        raise ValueError("Ambiguous native layout binding")
    return layouts


def _esp_idf_layout_settings(config):
    settings = {key: config[key] for key in _ESP_IDF_FLASH_KEYS}
    # Origin: SECURE_BOOT_SIGNING_KEY is a native logical File selection.
    # Rationale: executable/table trust is checked using verified public keys,
    # not key filenames; it is not a physical flash/layout constraint.
    layout_config = {key: config[key] for key in sorted(config)
                     if key.startswith(("PARTITION_TABLE_", "SECURE_BOOT", "BOOTLOADER_RECOVERY"))
                     and key != "SECURE_BOOT_SIGNING_KEY"}
    if config.get("SECURE_ENABLE_TEE"):
        layout_config.update({key: config[key] for key in sorted(config)
                              if key.startswith(("SECURE_ENABLE_TEE", "SECURE_TEE_"))})
    if config.get("SECURE_FLASH_ENC_ENABLED"):
        layout_config.update({key: config[key] for key in sorted(config)
                              if key.startswith(("SECURE_FLASH_", "SOC_FLASH_ENCRYPTION_"))})
    return settings, layout_config


def _esp_idf_layout_context(spec, model):
    config = _esp_idf_read(Path(spec["directory"]) / "config/sdkconfig.json")
    if _esp_idf_layout_settings(model["profiles"]["build"]["config_values"]) != _esp_idf_layout_settings(config):
        raise ValueError("Table model and resolved flash configuration differ")
    return _esp_idf_layout_settings(config)


def _esp_idf_native_layout(spec, layout):
    output = layout["output"]
    if not output.startswith("$GEN/"):
        raise ValueError("Native partition table must belong to its build tree")
    relative = output[len("$GEN/"):]
    if not relative or "\\" in relative or ":" in relative or any(part in ("", ".", "..") for part in relative.split("/")):
        raise ValueError("Invalid native partition-table output path")
    return Path(spec["native"]) / relative


def _esp_idf_flash_encryption(config, partitions, module):
    """Project resolved SDK policy; output BINs remain plaintext."""
    if not config.get("SECURE_FLASH_ENC_ENABLED"):
        return None
    modes = [name for name, symbol in (("development", "SECURE_FLASH_ENCRYPTION_MODE_DEVELOPMENT"),
                                      ("release", "SECURE_FLASH_ENCRYPTION_MODE_RELEASE")) if config.get(symbol)]
    if len(modes) != 1:
        raise ValueError("Flash encryption requires one SDK-selected mode")
    if config.get("SOC_FLASH_ENCRYPTION_XTS_AES"):
        scheme = "aes-xts"
    elif config.get("IDF_TARGET_ESP32"):
        scheme = "esp32"
    else:
        raise ValueError("Unsupported SDK flash-encryption scheme")
    # Origin: bootloader/Kconfig.projbuild flash-encryption key choice.
    # Rationale: espsecure accepts several lengths; the artifact must bind the
    # one actually selected for this SDK/chip, without using an operator key.
    key_choices = [size for symbol, size in (("SECURE_FLASH_ENCRYPTION_AES128_DERIVED", 16),
                                            ("SECURE_FLASH_ENCRYPTION_AES128", 32),
                                            ("SECURE_FLASH_ENCRYPTION_AES256", 64)) if config.get(symbol)]
    if scheme == "esp32":
        key_bytes = [24, 32]  # ESP32 eFuse coding is operator/device state.
    elif len(key_choices) == 1:
        key_bytes = key_choices
    elif not key_choices and config.get("SOC_FLASH_ENCRYPTION_XTS_AES_128") and not config.get("SOC_FLASH_ENCRYPTION_XTS_AES_256") and not config.get("SOC_FLASH_ENCRYPTION_XTS_AES_128_DERIVED"):
        key_bytes = [32]  # Older SDK with one available hardware key encoding.
    else:
        raise ValueError("Missing or ambiguous SDK flash-encryption key encoding")
    # Origin: esptool_py_partition_needs_encryption / SDK gen_esp32part SUBTYPES.
    # Rationale: ota/tee_ota/nvs_keys are encrypted independently of CSV flags.
    subtypes = module["SUBTYPES"][module["TYPES"]["data"]]
    implicit = {subtypes[name] for name in ("ota", "tee_ota", "nvs_keys") if name in subtypes}
    offsets = {hex(slot["offset"]) for slot in partitions.values()
               if slot.get("encrypted") or slot["type"] in (_ESP_IDF_PARTITION_TYPES["app"], _ESP_IDF_PARTITION_TYPES["bootloader"], _ESP_IDF_PARTITION_TYPES["partition_table"])
               or (slot["type"] == _ESP_IDF_PARTITION_TYPES["data"] and slot["subtype"] in implicit)}
    return dict(schema=1, state="plaintext", mode=modes[0], scheme=scheme, key_bytes=key_bytes,
                key_source="key-manager" if config.get("SECURE_FLASH_ENCRYPTION_KEY_SOURCE_KEY_MGR") else "efuses",
                encrypt_offsets=sorted(offsets, key=lambda offset: int(offset, 0)),
                limits={hex(slot["offset"]): slot["size"] for slot in partitions.values()})


def _esp_idf_encrypted_slot(table, slot):
    policy = table.get("flash_encryption")
    if slot.get("encrypted") and not policy:
        raise ValueError("Encrypted partition requires an active SDK flash-encryption policy")
    return bool(policy and hex(slot["offset"]) in policy["encrypt_offsets"])


def _esp_idf_resolved_table(spec, model, settings, layout_config):
    layouts = _esp_idf_layouts(model)
    if not layouts:
        raise ValueError("Configuration has no native partition-table producer; select a layout image with a native producer")
    layout = layouts[0]
    roots = dict(model["execution_roots"], **{"$GEN": spec["directory"]})
    native = _esp_idf_native_layout(spec, layout)
    module = tools._esp_idf_partition_module(spec["sdk"])
    for kind, value in module["TYPES"].items():
        if kind in _ESP_IDF_PARTITION_TYPES and value != _ESP_IDF_PARTITION_TYPES[kind]:
            raise ValueError("SDK partition types differ from the descriptor wire format")
    table_size = module["PARTITION_TABLE_SIZE"]
    if type(table_size) is not int or table_size <= 0:
        raise ValueError("Invalid SDK partition-table size")
    parsed = module["PartitionTable"].from_binary(native.read_bytes())
    csv = esp_idf_expand(layout["source"], roots)
    boot, offset = settings["BOOTLOADER_OFFSET_IN_FLASH"], settings["PARTITION_TABLE_OFFSET"]
    if boot < 0 or offset <= boot:
        raise ValueError("Invalid primary bootloader/partition-table placement")
    partitions, primary = {}, {}
    for part in parsed:
        if part.name in partitions:
            raise ValueError("Duplicate partition name: " + part.name)
        item = dict(offset=part.offset, size=part.size, type=part.type, subtype=part.subtype,
                    encrypted=bool(getattr(part, "encrypted", False)))
        tee_subtypes = {value: name for name, value in module.get("SUBTYPES", {}).get(_ESP_IDF_PARTITION_TYPES["app"], {}).items() if name in ("tee_0", "tee_1")}
        if part.type == _ESP_IDF_PARTITION_TYPES["app"] and part.subtype in tee_subtypes:
            item.update(executable_kind="tee", tee_slot=tee_subtypes[part.subtype])
        tee_ota = module.get("SUBTYPES", {}).get(_ESP_IDF_PARTITION_TYPES["data"], {}).get("tee_ota")
        if part.type == _ESP_IDF_PARTITION_TYPES["data"] and tee_ota is not None and part.subtype == tee_ota:
            item["data_kind"] = "tee_ota"
        partitions[part.name] = item
        # SDK system partitions use subtype 'primary' (zero). Older parsers
        # have no named system subtypes; schema 3 reserves that same zero ID.
        if part.type in (_ESP_IDF_PARTITION_TYPES["bootloader"], _ESP_IDF_PARTITION_TYPES["partition_table"]) and part.subtype == 0:
            if part.type in primary:
                raise ValueError("Duplicate primary system partition")
            primary[part.type] = item
    for name, address, size in (("bootloader", boot, offset - boot), ("partition_table", offset, table_size)):
        kind = _ESP_IDF_PARTITION_TYPES[name]
        item = primary.get(kind, dict(offset=address, size=size, type=kind, subtype=0, encrypted=False))
        if item["offset"] != address or item["size"] != size:
            raise ValueError("Primary system partition contradicts the selected SDK configuration")
        if name in partitions and partitions[name] != item:
            raise ValueError("Reserved primary partition name conflicts with CSV: " + name)
        partitions[name] = item
    unique = {tuple(item[key] for key in ("offset", "size", "type", "subtype")): item for item in partitions.values()}
    ordered = sorted(unique.values(), key=lambda item: item["offset"])
    for previous, current in zip(ordered, ordered[1:]):
        if previous["offset"] + previous["size"] > current["offset"]:
            raise ValueError("Overlapping resolved partitions")
    descriptor = dict(schema=3,
        source=csv, layout_config=layout_config,
        sdk_identity=spec["sdk_identity"], release=spec["release"], settings=settings,
        partitions=partitions, partitions_sha256=esp_idf_file_digest(csv),
        binary_sha256=esp_idf_file_digest(native))
    if model["profiles"]["build"]["config_values"].get("SECURE_SIGNED_APPS_ECDSA_SCHEME"):
        # Origin: partition_table/CMakeLists.txt requires V1 ECDSA table signing.
        # Rationale: BUILD_SIGNED_BINARIES controls native convenience commands,
        # not permission to publish an unsigned table under that SDK policy.
        descriptor["table_signature_required"] = True
    tee = model["profiles"]["build"].get("tee", {})
    if tee.get("mode") == "application":
        descriptor["tee_interface_sha256"] = tee["interface_sha256"]
    policy = _esp_idf_flash_encryption(model["profiles"]["build"]["config_values"], partitions, module)
    if policy:
        descriptor["flash_encryption"] = policy
    return descriptor, native


def _esp_idf_table(spec):
    model = _esp_idf_read(spec["model"])
    settings, layout_config = _esp_idf_layout_context(spec, model)
    table, native = _esp_idf_resolved_table(spec, model, settings, layout_config)
    Path(spec["binary_output"]).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(native, spec["binary_output"])
    esp_idf_write_json(spec["output"], table)


def _esp_idf_layout_constraints(values):
    """Keep layout constraints, excluding SDK table source-selection switches."""
    source_keys = ("PARTITION_TABLE_CUSTOM", "PARTITION_TABLE_FILENAME",
                   "PARTITION_TABLE_SINGLE_APP", "PARTITION_TABLE_TWO_OTA")
    return {key: value for key, value in values.items()
            if not key.startswith(source_keys)}


def _esp_idf_compatibility_evidence(spec, table):
    model = _esp_idf_read(spec["model"])
    profile = _esp_idf_flash_profile(model)
    settings, layout_config = _esp_idf_layout_settings(profile["config_values"])
    layouts = _esp_idf_layouts(model)
    # Source-selection settings describe a table producer, not the bootloader
    # that reads the resulting table from flash. Keep all physical/security
    # constraints; never infer an input file from an unused Kconfig filename.
    compatible = (table["layout_config"] == layout_config if layouts else
                  _esp_idf_layout_constraints(table["layout_config"]) == _esp_idf_layout_constraints(layout_config))
    if (table["sdk_identity"] != spec["sdk_identity"] or table["release"] != spec["release"]
            or table["settings"] != settings or not compatible):
        raise ValueError("Image configuration and selected layout differ")
    if esp_idf_file_digest(spec["table_binary"]) != table["binary_sha256"]:
        raise ValueError("Partition-table binary differs from descriptor")
    tee = profile.get("tee", {})
    if tee.get("mode") == "secure" and (not tee.get("interface_sha256") or tee.get("interface_sha256") != table.get("tee_interface_sha256")):
        raise ValueError("TEE and application secure-service interfaces differ")
    if tee.get("mode") == "secure" and tee.get("partition_table_sha256") != table["binary_sha256"]:
        raise ValueError("TEE image was configured with another partition table")
    native_digest = None
    if layouts:
        native_digest = esp_idf_file_digest(_esp_idf_native_layout(spec, layouts[0]))
        if native_digest != table["binary_sha256"]:
            raise ValueError("Image layout differs from the selected partition table")
    return dict(schema=1, mode="native" if layouts else "constraints",
        model_sha256=esp_idf_file_digest(spec["model"]),
        table_sha256=esp_idf_file_digest(spec["table"]),
        table_binary_sha256=esp_idf_file_digest(spec["table_binary"]),
        native_binary_sha256=native_digest)


def _esp_idf_layout_compatibility(spec, table):
    model = _esp_idf_read(spec["model"])
    _esp_idf_flash_profile(model)
    settings, layout_config = _esp_idf_layout_context(spec, model)
    if _esp_idf_layouts(model):
        own, _ = _esp_idf_resolved_table(spec, model, settings, layout_config)
        if own != table:
            raise ValueError("Image layout differs from the selected partition table")
    esp_idf_write_json(spec["output"], _esp_idf_compatibility_evidence(spec, table))


def _esp_idf_select(table, partition):
    if not partition or partition not in table["partitions"]:
        raise ValueError("Unknown partition: " + partition)
    return table["partitions"][partition]


def _esp_idf_filename(name):
    path = PurePosixPath(name)
    if (not name or "\\" in name or ":" in name or path.is_absolute()
            or any(part in ("", ".", "..") for part in name.split("/"))):
        raise ValueError("Invalid publication target name: " + name)
    return name + ".bin"


def _esp_idf_signature_hashes(security, proof):
    keys = security.get("public_keys", [security["public_key"]])
    hashes = [esp_idf_file_digest(key) for key in keys]
    expected = proof.get("public_keys_sha256", [proof.get("public_key_sha256")])
    if (not keys or keys[0] != security["public_key"] or len(set(hashes)) != len(hashes)
            or hashes != expected or hashes[0] != proof.get("public_key_sha256")
            or len(hashes) != proof.get("signer_count", 1)):
        raise ValueError("Signature evidence differs from its required public signer set")
    return hashes


def _esp_idf_validation(spec, table):
    profile = _esp_idf_flash_profile(_esp_idf_read(spec["model"])) if spec.get("model") else None
    if esp_idf_file_digest(spec["table_binary"]) != table["binary_sha256"]:
        raise ValueError("Partition-table binary differs from descriptor")
    compatibility = None
    if spec.get("model") and spec["model"] != spec["table_model"]:
        if not spec.get("compatibility"):
            raise ValueError("Image requires explicit layout compatibility evidence")
        compatibility = _esp_idf_read(spec["compatibility"])
        if compatibility != _esp_idf_compatibility_evidence(spec, table):
            raise ValueError("Layout compatibility does not match its model or table")
    elif spec.get("compatibility"):
        raise ValueError("Unexpected layout compatibility evidence")
    partition = spec.get("partition", "")
    slot = _esp_idf_select(table, partition)
    encrypted = _esp_idf_encrypted_slot(table, slot)
    if slot["type"] == _ESP_IDF_PARTITION_TYPES["partition_table"]:
        raise ValueError("Primary partition table is included automatically by the package")
    policy, limit = None, slot["size"]
    if profile is not None:
        if any(profile["config_values"][key] != value for key, value in table["settings"].items()):
            raise ValueError("Image and partition table have incompatible flash settings")
        policy = profile["size_policy"]
        if policy["type"] == "tee_partition":
            if slot["type"] != _ESP_IDF_PARTITION_TYPES["app"] or slot.get("executable_kind") != "tee" or profile.get("tee", {}).get("mode") != "secure":
                raise ValueError("TEE executable requires a typed TEE application partition")
            native = [part for part in table["partitions"].values() if part.get("executable_kind") == "tee" and part.get("tee_slot") == policy["subtype"]]
            if len(native) != 1:
                raise ValueError("TEE native size policy requires one SDK-selected reference partition")
            limit = min(limit, native[0]["size"])
        elif policy["type"] == "app_partition":
            if slot["type"] != _ESP_IDF_PARTITION_TYPES["app"] or slot.get("executable_kind") == "tee":
                raise ValueError("Application image requires an application partition")
        elif policy["type"] == "flash_region":
            if slot["type"] != _ESP_IDF_PARTITION_TYPES["bootloader"] or slot["subtype"] != 0 or policy["offset"] != slot["offset"]:
                raise ValueError("Image has incompatible fixed flash placement")
            limit = min(limit, policy["limit"])
        else:
            raise ValueError("Unsupported image size policy: " + policy["type"])
    elif slot["type"] in (_ESP_IDF_PARTITION_TYPES["app"], _ESP_IDF_PARTITION_TYPES["bootloader"]):
        raise ValueError("Executable partition requires a typed image")
    security = spec.get("security")
    proof = _esp_idf_read(security["evidence"]) if security else None
    offset = slot["offset"]
    if proof and proof.get("operation") == "bootloader-digest":
        from esptool.targets.esp32 import ESP32ROM
        values = profile["config_values"] if profile else {}
        if (not profile or policy["type"] != "flash_region" or not values.get("SECURE_BOOTLOADER_REFLASHABLE")
                or not values.get("IDF_TARGET_ESP32") or slot["offset"] != ESP32ROM.BOOTLOADER_FLASH_OFFSET or proof.get("version") != 1):
            raise ValueError("V1 digest envelope requires the SDK ESP32 reflashable bootloader placement")
        # Origin: ESP32 espsecure digest-secure-bootloader emits digest at zero,
        # followed by its firmware at ESP32ROM.BOOTLOADER_FLASH_OFFSET.
        offset, limit = 0, limit + slot["offset"]
    size = Path(spec["binary"]).stat().st_size
    if not size or size > limit:
        raise ValueError(f"Image has {size} bytes; its partition allows 1..{limit}")
    required = profile is not None and (
        (policy["type"] in ("app_partition", "tee_partition") and profile["config_values"].get("SECURE_SIGNED_APPS"))
        or (policy["type"] == "flash_region" and (profile["config_values"].get("SECURE_BOOT_V2_ENABLED") or profile["config_values"].get("SECURE_BOOTLOADER_REFLASHABLE"))))
    if required and not security:
        raise ValueError("Selected SDK policy requires a verified signed image before publication")
    if security:
        proof = _esp_idf_read(security["evidence"])
        if (proof.get("schema") != 1 or proof.get("kind") != ("image" if profile is not None else "data")
                or type(proof.get("version")) is not int or proof["version"] not in (1, 2) or proof.get("sdk_identity") != spec["sdk_identity"]
                or proof.get("release") != spec["release"] or proof.get("chip") != table["settings"]["IDF_TARGET"]
                or proof.get("binary_sha256") != esp_idf_file_digest(spec["binary"])
                or proof.get("public_key_sha256") != esp_idf_file_digest(security["public_key"])):
            raise ValueError("Signature evidence differs from its artifact, SDK or public key")
        signer_hashes = _esp_idf_signature_hashes(security, proof)
        if profile is not None:
            values = profile["config_values"]
            schemes = [(version, scheme) for symbol, version, scheme in (
                ("SECURE_SIGNED_APPS_ECDSA_SCHEME", 1, "ecdsa"),
                ("SECURE_SIGNED_APPS_RSA_SCHEME", 2, "rsa"),
                ("SECURE_SIGNED_APPS_ECDSA_V2_SCHEME", 2, "ecdsa"),
            ) if values.get(symbol)]
            if len(schemes) != 1 or proof.get("scheme") != schemes[0][1]:
                raise ValueError("Signature scheme differs from the selected SDK policy")
            expected = schemes[0][0]
            bits = [int(name.removeprefix("SECURE_BOOT_ECDSA_KEY_LEN_").removesuffix("_BITS")) for name, enabled in values.items() if enabled is True and name.startswith("SECURE_BOOT_ECDSA_KEY_LEN_") and name.endswith("_BITS")]
            if len(bits) > 1 or (bits and proof.get("key_bits") != bits[0]):
                raise ValueError("Signature curve differs from the selected SDK policy")
            if policy["type"] == "flash_region" and expected == 1 and proof.get("operation") != "bootloader-digest":
                raise ValueError("V1 bootloader publication requires its SDK digest envelope")
            if proof["version"] != expected:
                raise ValueError("Signature version differs from the selected SDK policy")
            capacity = values.get("SOC_EFUSE_SECURE_BOOT_KEY_DIGESTS", 1) if expected == 2 else 1
            if type(capacity) is not int or len(signer_hashes) > capacity:
                raise ValueError("Signature set exceeds the selected SDK/chip capacity")
    evidence = dict(schema=5, table_sha256=esp_idf_file_digest(spec["table"]),
        compatibility_sha256=esp_idf_file_digest(spec["compatibility"]) if compatibility else None,
        binary_sha256=esp_idf_file_digest(spec["binary"]),
        model_sha256=esp_idf_file_digest(spec["model"]) if spec.get("model") else None,
        policy=policy, partition=partition, offset=offset, limit=limit, size=size,
        filename=_esp_idf_filename(spec["name"]))
    if table.get("flash_encryption"):
        evidence["flash_encrypted"] = encrypted
    if proof:
        evidence["security_sha256"] = esp_idf_file_digest(security["evidence"])
    return evidence


def _esp_idf_partition(spec, table):
    evidence = _esp_idf_validation(spec, table)
    esp_idf_write_json(spec["validation"], evidence)


def _esp_idf_native_artifacts(directory, table):
    """Validate native target outputs against their owning resolved layout."""
    root = Path(directory)
    index = _esp_idf_read(root / "index.json")
    if index.get("schema") != 2 or not isinstance(index.get("artifacts"), list):
        raise ValueError("Unsupported native publication index")
    seen = set()
    for artifact in index["artifacts"]:
        if artifact["role"] != "flash" or artifact["binding"] not in ("producer", "file"):
            raise ValueError("Unsupported native publication binding")
        logical = artifact["output"]
        if not logical.startswith("$GEN/"):
            raise ValueError("Native publication output must belong to its build tree")
        relative = logical[len("$GEN/"):]
        if not relative or "\\" in relative or ":" in relative or any(part in ("", ".", "..") for part in relative.split("/")) or relative == "index.json":
            raise ValueError("Invalid native publication output path: " + logical)
        if logical in seen:
            raise ValueError("Duplicate native publication output: " + logical)
        seen.add(logical)
        if artifact["encrypted"] and not table.get("flash_encryption"):
            raise ValueError("Encrypted native publication requires an active SDK flash-encryption policy")
        validation = artifact["validation"]
        if validation.get("size") not in ("bounded", "exact") or not validation.get("types"):
            raise ValueError("Unsupported native artifact placement contract")
        slots = [slot for slot in table["partitions"].values() if slot["offset"] == artifact["offset"] and slot["type"] in validation["types"] and ("subtypes" not in validation or slot["subtype"] in validation["subtypes"])]
        if not slots or any(slot != slots[0] for slot in slots):
            raise ValueError("Native output does not select an unambiguous compatible partition")
        slot = slots[0]
        encrypted = _esp_idf_encrypted_slot(table, slot)
        policy = table.get("flash_encryption")
        if policy and policy["mode"] == "development":
            # Native ALWAYS_PLAINTEXT is an explicit SDK producer decision.
            encrypted = artifact["encrypted"]
        binary = root / relative
        # This is a declared Bazel input tree. Its regular producer outputs can
        # appear here as sandbox input symlinks. Keep the validated lexical
        # artifact path; physical output checks belong to the producing action.
        if not binary.is_file():
            raise ValueError("Missing or invalid native publication binary: " + relative)
        size = binary.stat().st_size
        if size <= 0 or size > slot["size"] or ((validation["size"] == "exact" or slot.get("data_kind") == "tee_ota") and size != slot["size"]):
            raise ValueError("Native output size violates its partition contract")
        evidence = dict(offset=slot["offset"], limit=slot["size"], size=size,
            filename="native/" + relative, target=artifact["name"], binary_sha256=esp_idf_file_digest(binary))
        if policy:
            evidence["flash_encrypted"] = encrypted
        yield evidence, binary


def _esp_idf_package(spec, table):
    purpose = spec.get("purpose", "deployment")
    if purpose not in ("deployment", "secure_boot_v1_bootstrap", "secure_boot_v1_update"):
        raise ValueError("Unsupported package purpose")
    one_time = bool(table["layout_config"].get("SECURE_BOOT_V1_ENABLED") and table["layout_config"].get("SECURE_BOOTLOADER_ONE_TIME_FLASH"))
    if one_time != (purpose != "deployment"):
        raise ValueError("One-time Secure Boot V1 requires an explicit bootstrap/update package purpose")
    if one_time and table["settings"]["IDF_TARGET"] != "esp32":
        raise ValueError("One-time Secure Boot V1 provisioning requires the SDK ESP32 profile")
    if one_time and (not isinstance(spec.get("python_metadata"), str) or not spec["python_metadata"]):
        raise ValueError("One-time V1 publication requires declared SDK Python provenance")
    table_filename = _esp_idf_filename(spec["table_name"])
    if esp_idf_file_digest(spec["table_binary"]) != table["binary_sha256"]:
        raise ValueError("Partition-table binary does not match its descriptor")
    slot = _esp_idf_select(table, "partition_table")
    encrypted = _esp_idf_encrypted_slot(table, slot)
    deployment = spec.get("deployment_table", spec["table_binary"])
    table_security = spec.get("table_security")
    table_proof = None
    if table_security:
        table_proof = _esp_idf_read(table_security["evidence"])
        if (table_proof.get("schema") != 1 or table_proof.get("kind") != "table"
                or table_proof.get("version") != 1 or table_proof.get("scheme") != "ecdsa"
                or table_proof.get("sdk_identity") != table["sdk_identity"]
                or table_proof.get("release") != table["release"]
                or table_proof.get("chip") != table["settings"]["IDF_TARGET"]
                or table_proof.get("source_sha256") != table["binary_sha256"]
                or table_proof.get("binary_sha256") != esp_idf_file_digest(deployment)
                or table_proof.get("public_key_sha256") != esp_idf_file_digest(table_security["public_key"])):
            raise ValueError("Deployment table evidence differs from its semantic layout, SDK or key")
        if len(_esp_idf_signature_hashes(table_security, table_proof)) != 1:
            raise ValueError("V1 deployment table requires one verification key")
    if table.get("table_signature_required"):
        if not table_proof or table_proof.get("operation"):
            raise ValueError("Selected SDK policy requires a verified signed deployment table")
    elif Path(deployment).read_bytes() != Path(spec["table_binary"]).read_bytes():
        raise ValueError("Unsigned deployment table differs from its semantic layout")
    size = Path(deployment).stat().st_size
    if not size or size > slot["size"]:
        raise ValueError("Partition-table binary does not fit its primary partition")
    validated = [dict(offset=slot["offset"], limit=slot["size"], filename=table_filename, binary_sha256=esp_idf_file_digest(deployment))]
    if table.get("flash_encryption"):
        validated[0]["flash_encrypted"] = encrypted
    names, selectors = {"flasher_args.json", table_filename}, set()
    if not spec["partitions"]:
        raise ValueError("Package requires at least one checked partition")
    image_keys = set()
    capacities = []
    versions = set()
    applications, bootloaders = 0, 0
    if table.get("table_signature_required"):
        image_keys.add(table_proof["public_key_sha256"])
        capacities.append(1)
        versions.add(1)
    for binding in spec["partitions"]:
        own = _esp_idf_read(binding["table"])
        if own != table or esp_idf_file_digest(binding["table_binary"]) != table["binary_sha256"]:
            raise ValueError("Package partitions have incompatible resolved partition tables or flash settings")
        evidence = _esp_idf_read(binding["validation"])
        if evidence != _esp_idf_validation(binding, own):
            raise ValueError("Partition validation does not match its binary, model or table")
        physical = evidence["offset"]
        if physical in selectors:
            raise ValueError("Duplicate package target partition")
        selectors.add(physical)
        filename = evidence["filename"]
        if filename in names:
            raise ValueError("Duplicate or reserved package filename: " + filename)
        names.add(filename)
        validated.append(evidence)
        slot = _esp_idf_select(table, binding["partition"])
        applications += slot["type"] == _ESP_IDF_PARTITION_TYPES["app"]
        bootloaders += slot["type"] == _ESP_IDF_PARTITION_TYPES["bootloader"]
        if one_time and binding.get("model"):
            values = _esp_idf_read(binding["model"])["profiles"]["build"]["config_values"]
            if not values.get("SECURE_BOOT_V1_ENABLED") or not values.get("SECURE_BOOTLOADER_ONE_TIME_FLASH"):
                raise ValueError("One-time V1 package contains another executable security policy")
            if slot["type"] == _ESP_IDF_PARTITION_TYPES["bootloader"]:
                if binding.get("security"):
                    raise ValueError("One-time V1 bootloader must use the raw native bootstrap image")
                if not binding.get("native_public_key"):
                    raise ValueError("One-time V1 bootloader requires its native public verification binding")
                image_keys.add(esp_idf_file_digest(binding["native_public_key"]))
                capacities.append(1)
                versions.add(1)
        if binding.get("security") and binding.get("model"):
            proof = _esp_idf_read(binding["security"]["evidence"])
            image_keys.update(_esp_idf_signature_hashes(binding["security"], proof))
            values = _esp_idf_read(binding["model"])["profiles"]["build"]["config_values"]
            capacities.append(values.get("SOC_EFUSE_SECURE_BOOT_KEY_DIGESTS", 1) if proof["version"] == 2 else 1)
            versions.add(proof["version"])
    trusted = spec.get("trusted_keys", [])
    if trusted:
        allowed = [esp_idf_file_digest(item["public_key"]) for item in trusted]
        if (len(set(allowed)) != len(allowed) or not image_keys or not image_keys.issubset(allowed)
                or any(item["version"] not in versions for item in trusted)
                or not capacities or any(type(capacity) is not int or len(allowed) > capacity for capacity in capacities)):
            raise ValueError("Package trust set differs from its executable/table signers or SDK/chip capacity")
    elif len(image_keys) > 1:
        raise ValueError("Package executable images use different signing keys; no multi-key publication contract is declared")
    if purpose == "secure_boot_v1_bootstrap" and (bootloaders != 1 or not applications):
        raise ValueError("One-time V1 bootstrap requires a bootloader and signed application")
    if purpose == "secure_boot_v1_update" and bootloaders:
        raise ValueError("One-time V1 update must not replace the bootstrap bootloader")
    native = {}
    for source in spec.get("native_sources", []):
        if _esp_idf_read(source["table"]) != table or esp_idf_file_digest(source["table_binary"]) != table["binary_sha256"]:
            raise ValueError("Native artifacts have incompatible resolved partition tables")
        for evidence, binary in _esp_idf_native_artifacts(source["directory"], table):
            key = evidence["offset"]
            if key in selectors:
                raise ValueError("Native artifact conflicts with an explicit package partition")
            if key in native:
                if native[key][0] != evidence:
                    raise ValueError("Conflicting native artifacts for one package partition")
                continue
            if evidence["filename"] in names:
                raise ValueError("Duplicate or reserved package filename: " + evidence["filename"])
            names.add(evidence["filename"])
            native[key] = (evidence, binary)
            validated.append(evidence)
    validated.sort(key=lambda item: (item["offset"], item["filename"]))
    for previous, current in zip(validated, validated[1:]):
        if previous["offset"] + previous["limit"] > current["offset"]:
            raise ValueError("Overlapping package partitions")
    if spec.get("native_output"):
        destination = Path(spec["native_output"])
        destination.mkdir(parents=True, exist_ok=True)
        for evidence, binary in native.values():
            output = destination / PurePosixPath(evidence["filename"]).relative_to("native")
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(binary, output)
    settings = table["settings"]
    manifest = dict(
        write_flash_args=["--flash-mode", settings["ESPTOOLPY_FLASHMODE"], "--flash-size", settings["ESPTOOLPY_FLASHSIZE"], "--flash-freq", settings["ESPTOOLPY_FLASHFREQ"]],
        flash_settings=dict(flash_mode=settings["ESPTOOLPY_FLASHMODE"], flash_size=settings["ESPTOOLPY_FLASHSIZE"], flash_freq=settings["ESPTOOLPY_FLASHFREQ"]),
        flash_files={hex(item["offset"]): item["filename"] for item in validated},
        extra_esptool_args=dict(after="hard-reset", before="default-reset", stub=True, chip=settings["IDF_TARGET"]))
    if table.get("flash_encryption"):
        manifest["flash_encryption"] = dict(table["flash_encryption"],
            encrypt_offsets=[hex(item["offset"]) for item in validated if item["flash_encrypted"]],
            limits={hex(item["offset"]): item["limit"] for item in validated},
            sha256={hex(item["offset"]): item["binary_sha256"] for item in validated})
    if one_time:
        # Origin: module-owned operator purpose/integrity wire schema.
        # Rationale: explicit first-boot authorization and immutable package
        # bytes must be checked before accessing an operator-selected device.
        manifest["security_provisioning"] = dict(schema=1, secure_boot="v1",
            workflow="bootstrap" if purpose == "secure_boot_v1_bootstrap" else "update",
            sdk_identity=table["sdk_identity"], release=table["release"], python_metadata=spec.get("python_metadata"),
            sha256={hex(item["offset"]): item["binary_sha256"] for item in validated})
    esp_idf_write_json(spec["output"], manifest)


def esp_idf_publication_action(spec):
    """Execute a declared native table, checked partition or package operation."""
    operation = spec["operation"]
    if operation == "table":
        _esp_idf_table(spec)
        return
    table = _esp_idf_read(spec["table"])
    if table.get("schema") != 3:
        raise ValueError("Unsupported partition-table descriptor schema")
    if operation == "layout_compatibility":
        _esp_idf_layout_compatibility(spec, table)
    elif operation == "partition":
        _esp_idf_partition(spec, table)
    elif operation == "package":
        _esp_idf_package(spec, table)
    else:
        raise ValueError("Unknown publication operation: " + operation)
