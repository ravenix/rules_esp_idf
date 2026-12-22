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
    layout_config = {key: config[key] for key in sorted(config)
                     if key.startswith(("PARTITION_TABLE_", "SECURE_BOOT", "BOOTLOADER_RECOVERY"))}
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
    return dict(schema=3,
        source=csv, layout_config=layout_config,
        sdk_identity=spec["sdk_identity"], release=spec["release"], settings=settings,
        partitions=partitions, partitions_sha256=esp_idf_file_digest(csv),
        binary_sha256=esp_idf_file_digest(native)), native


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
    if slot.get("encrypted"):
        raise ValueError("Encrypted partition publication requires an explicit supported encryption contract")
    if slot["type"] == _ESP_IDF_PARTITION_TYPES["partition_table"]:
        raise ValueError("Primary partition table is included automatically by the package")
    policy, limit = None, slot["size"]
    if profile is not None:
        if any(profile["config_values"][key] != value for key, value in table["settings"].items()):
            raise ValueError("Image and partition table have incompatible flash settings")
        policy = profile["size_policy"]
        if policy["type"] == "app_partition":
            if slot["type"] != _ESP_IDF_PARTITION_TYPES["app"]:
                raise ValueError("Application image requires an application partition")
        elif policy["type"] == "flash_region":
            if slot["type"] != _ESP_IDF_PARTITION_TYPES["bootloader"] or slot["subtype"] != 0 or policy["offset"] != slot["offset"]:
                raise ValueError("Image has incompatible fixed flash placement")
            limit = min(limit, policy["limit"])
        else:
            raise ValueError("Unsupported image size policy: " + policy["type"])
    elif slot["type"] in (_ESP_IDF_PARTITION_TYPES["app"], _ESP_IDF_PARTITION_TYPES["bootloader"]):
        raise ValueError("Executable partition requires a typed image")
    size = Path(spec["binary"]).stat().st_size
    if not size or size > limit:
        raise ValueError(f"Image has {size} bytes; its partition allows 1..{limit}")
    return dict(schema=5, table_sha256=esp_idf_file_digest(spec["table"]),
        compatibility_sha256=esp_idf_file_digest(spec["compatibility"]) if compatibility else None,
        binary_sha256=esp_idf_file_digest(spec["binary"]),
        model_sha256=esp_idf_file_digest(spec["model"]) if spec.get("model") else None,
        policy=policy, partition=partition, offset=slot["offset"], limit=limit, size=size,
        filename=_esp_idf_filename(spec["name"]))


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
        if artifact["encrypted"]:
            raise ValueError("Encrypted native publication requires an explicit supported encryption contract")
        validation = artifact["validation"]
        if validation.get("size") not in ("bounded", "exact") or not validation.get("types"):
            raise ValueError("Unsupported native artifact placement contract")
        slots = [slot for slot in table["partitions"].values() if slot["offset"] == artifact["offset"] and slot["type"] in validation["types"] and ("subtypes" not in validation or slot["subtype"] in validation["subtypes"])]
        if not slots or any(slot != slots[0] for slot in slots):
            raise ValueError("Native output does not select an unambiguous compatible partition")
        slot = slots[0]
        if slot.get("encrypted"):
            raise ValueError("Encrypted native publication requires an explicit supported encryption contract")
        binary = root / relative
        # This is a declared Bazel input tree. Its regular producer outputs can
        # appear here as sandbox input symlinks. Keep the validated lexical
        # artifact path; physical output checks belong to the producing action.
        if not binary.is_file():
            raise ValueError("Missing or invalid native publication binary: " + relative)
        size = binary.stat().st_size
        if size <= 0 or size > slot["size"] or (validation["size"] == "exact" and size != slot["size"]):
            raise ValueError("Native output size violates its partition contract")
        yield dict(offset=slot["offset"], limit=slot["size"], size=size,
            filename="native/" + relative, target=artifact["name"], binary_sha256=esp_idf_file_digest(binary)), binary


def _esp_idf_package(spec, table):
    table_filename = _esp_idf_filename(spec["table_name"])
    if esp_idf_file_digest(spec["table_binary"]) != table["binary_sha256"]:
        raise ValueError("Partition-table binary does not match its descriptor")
    slot = _esp_idf_select(table, "partition_table")
    if slot.get("encrypted"):
        raise ValueError("Encrypted partition publication requires an explicit supported encryption contract")
    size = Path(spec["table_binary"]).stat().st_size
    if not size or size > slot["size"]:
        raise ValueError("Partition-table binary does not fit its primary partition")
    validated = [dict(offset=slot["offset"], limit=slot["size"], filename=table_filename)]
    names, selectors = {"flasher_args.json", table_filename}, set()
    if not spec["partitions"]:
        raise ValueError("Package requires at least one checked partition")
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
    esp_idf_write_json(spec["output"], dict(
        write_flash_args=["--flash-mode", settings["ESPTOOLPY_FLASHMODE"], "--flash-size", settings["ESPTOOLPY_FLASHSIZE"], "--flash-freq", settings["ESPTOOLPY_FLASHFREQ"]],
        flash_settings=dict(flash_mode=settings["ESPTOOLPY_FLASHMODE"], flash_size=settings["ESPTOOLPY_FLASHSIZE"], flash_freq=settings["ESPTOOLPY_FLASHFREQ"]),
        flash_files={hex(item["offset"]): item["filename"] for item in validated},
        extra_esptool_args=dict(after="hard-reset", before="default-reset", stub=True, chip=settings["IDF_TARGET"])))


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
