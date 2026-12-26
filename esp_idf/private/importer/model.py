"""Canonical ESP-IDF execution models and compilation context identities."""

import json
import re

if __package__:
    from .common import ESP_IDF_APP_DESCRIPTOR_TEXT_BYTES, ESP_IDF_SCHEMA, esp_idf_digest
else:  # Direct repository-tool invocation.
    from common import ESP_IDF_APP_DESCRIPTOR_TEXT_BYTES, ESP_IDF_SCHEMA, esp_idf_digest


def esp_idf_sdk_closure(profile, roots, public_only=False):
    nodes = profile["sdk_components"]
    pending = list(roots) + profile["common_components"]
    visited = []
    while pending:
        name = pending.pop(0)
        if name in visited:
            continue
        if name not in nodes:
            raise ValueError("Unknown SDK dependency: " + name)
        visited.append(name)
        pending += nodes[name]["public"]
        if not public_only:
            pending += nodes[name]["private"]
            pending += nodes[name].get("link", [])
    return visited


def esp_idf_compilation_identity(profile):
    """Resolved compilation scope, never the labels used to supply its inputs."""
    directory = profile["project_directory"]
    identity = {
        "config": profile["config_values"],
        "project_directory": directory,
        "project_scope": profile.get("project_scope") or directory,
    }
    manifest_edges = {
        manifest["name"]: {key: manifest[key] for key in ["public", "private"]}
        for manifest in profile.get("manifests", {}).values()
        if manifest["public"] or manifest["private"]
    }
    if manifest_edges:
        identity["manifest_dependencies"] = manifest_edges
    # Metadata only separates application contexts when CMake exposes it to
    # application compilation or configuration. SDK-private flags stay local.
    visible = [
        profile.get("application_settings", {}),
        profile.get("environment", {}),
        {
            name: node["public_context"]
            for name, node in profile.get("sdk_components", {}).items()
        },
    ]
    metadata = esp_idf_metadata_projection(visible, profile)
    if metadata:
        identity["application_metadata"] = metadata
    return identity


def esp_idf_context_semantics(profile):
    # Metadata and CSV bindings are separate from shared CMake compile semantics.
    ignored = {
        "defaults",
        "kconfig_root_labels",
        "project_directory",
        "project_scope",
        "project_name",
        "project_version",
        "native_producers",
        "producer_roots",
        "artifacts",
        "manifests",
        "resolved_sources",
        "executable",
        "configure_links",
        "configure_files",
        "tee",
        "image",
        "size_policy",
    }
    result = {k: v for k, v in profile.items() if k not in ignored}
    if "native_producers" in profile:
        if __package__:
            from .producers import esp_idf_producer_closure
        else:
            from producers import esp_idf_producer_closure
        result["compile_producers"] = esp_idf_producer_closure(profile["native_producers"], profile["producer_roots"]["compile"])
    return result


def esp_idf_canonical_contexts(model):
    """Fold equivalent resolved profiles, preserving explicit configuration identities."""
    profiles = model["profiles"]
    if any("base" in profile for profile in profiles.values()):
        raise ValueError("Profile inheritance is unsupported; declare independent defaults")
    groups, mapping = {}, {}
    for name, profile in profiles.items():
        # Stable ownership: component/model edits must not rename unrelated outputs.
        key = esp_idf_digest(esp_idf_compilation_identity(profile))
        if key in groups:
            representative = profiles[groups[key][0]]
            if esp_idf_context_semantics(profile) != esp_idf_context_semantics(
                representative
            ):
                raise ValueError(
                    "Equal compilation scope has conflicting CMake/project semantics: "
                    + name
                    + "; use distinct project_scope values for distinct projects"
                )
        mapping[name] = key
        groups.setdefault(key, []).append(name)
    model["profile_contexts"] = mapping
    model["contexts"] = {
        key: min(names)
        for key, names in groups.items()
    }
    esp_idf_metadata_variants(model)


def esp_idf_metadata_projection(values, profile):
    """Only metadata tokens referenced by imported settings affect this group."""
    text = json.dumps(values, sort_keys=True)
    roots = {
        "$PROJECT_NAME": profile["project_name"],
        "$PROJECT_VERSION": profile["project_version"],
    }
    return {
        token: value[:ESP_IDF_APP_DESCRIPTOR_TEXT_BYTES - 1].replace("\\", "\\\\").replace('"', '\\"')
        for token, value in roots.items()
        if token in text
    }


def esp_idf_producer_variants(profile):
    """Project metadata through each output's actual native producer closure."""
    recipes = profile.get("native_producers", {})
    variants, pending = {}, set(recipes)
    while pending:
        ready = [value for value in pending if all(dependency in variants for dependency in recipes[value].get("dependencies", []))]
        if not ready:
            raise ValueError("Unknown or cyclic metadata producer dependency")
        for value in sorted(ready):
            projection = esp_idf_metadata_projection(recipes[value], profile)
            children = [variants[dependency] for dependency in recipes[value].get("dependencies", [])]
            variants[value] = esp_idf_digest([projection, children]) if projection or any(children) else ""
            pending.remove(value)
    return variants


def esp_idf_metadata_variants(model):
    """Bind metadata independently of shared Kconfig and SDK object ownership."""
    variants, mapping = {}, {}
    for name, profile in model["profiles"].items():
        context = model["profile_contexts"][name]
        metadata = {key: profile[key] for key in ("project_name", "project_version")}
        variant_id = esp_idf_digest(metadata)
        mapping[name] = variant_id
        if variant_id in variants.setdefault(context, {}):
            continue
        groups = {}
        producers = esp_idf_producer_variants(profile)
        for setting_id, settings in model.get("settings", {}).items():
            projection = esp_idf_metadata_projection(settings, profile)
            groups[setting_id] = esp_idf_digest(projection) if projection else ""
        components, pending = {}, set(profile["components"])
        while pending:
            ready = [
                key
                for key in pending
                if all(
                    child in components
                    for child in model["components"][profile["components"][key]][
                        "object_archives"
                    ]
                )
            ]
            if not ready:
                raise ValueError("Unknown or cyclic object archive dependency")
            for key in ready:
                component = model["components"][profile["components"][key]]
                group_ids = [groups[group["settings"]] for group in component["groups"]]
                group_ids += [producers[value] for group in component["groups"] for value in group["srcs"] + group.get("inputs", []) if value in producers]
                child_ids = [
                    components[child] for child in component["object_archives"]
                ]
                components[key] = (
                    esp_idf_digest([group_ids, child_ids])
                    if any(group_ids + child_ids)
                    else ""
                )
                pending.remove(key)
        variants[context][variant_id] = dict(
            metadata, groups=groups, components=components, producers=producers
        )
    model["metadata_variants"] = variants
    model["profile_variants"] = mapping


def esp_idf_validate_target_defaults(chip, defaults):
    """A default must not silently disagree with the authoritative SDK target."""
    for files in defaults.values():
        for file in files:
            for target in re.findall(
                r'^\s*CONFIG_IDF_TARGET="([^"\n]+)"\s*$', file.read_text(), re.M
            ):
                if target != chip:
                    raise ValueError(
                        f"CONFIG_IDF_TARGET={target} in {file} differs from SDK chip {chip}"
                    )


def esp_idf_native_toolchain_options(model):
    """Share neutral libraries across image contexts with equal machine ABI."""
    toolchains, contexts = {}, {}
    for key, representative in model["contexts"].items():
        profile = model["profiles"][representative]
        settings = profile.get("application_settings")
        if settings:
            options = settings["C"]["options"]
        else:
            options = [
                value
                for component in profile["components"].values()
                for group in model["components"][component]["groups"]
                for value in model["settings"][group["settings"]]["options"]
            ]
        machine = list(
            dict.fromkeys(value for value in options if value.startswith("-m"))
        )
        dialect = list(
            dict.fromkeys(
                value
                for value in options
                if value.startswith("-std=") and "++" not in value
            )
        )
        if len(dialect) > 1:
            raise ValueError("Conflicting C dialects in SDK compilation context " + key)
        flags = dict(target_flags=machine, c_flags=dialect)
        config = profile.get("config_values", {})
        if config.get("LIBC_NEWLIB"):
            flags["libc"] = "newlib"
        elif config.get("LIBC_PICOLIBC"):
            flags["libc"] = "picolibc"
        elif "newlib" in profile.get(
            "sdk_components", {}
        ) or "esp-idf/newlib/libnewlib.a" in profile.get("components", {}):
            # SDKs predating selectable libc expose newlib through their build
            # graph rather than a CONFIG_LIBC_NEWLIB symbol. Keep ABI isolation.
            flags["libc"] = "newlib"
        identity = esp_idf_digest(flags)
        contexts[key] = identity
        toolchains[identity] = flags
    return dict(contexts=contexts, toolchains=toolchains)


def esp_idf_pack(profiles):
    settings, components = {}, {}
    packed = {}
    for name, profile in profiles.items():
        output = {k: v for k, v in profile.items() if k != "components"}
        output["components"] = {}
        for key, description in profile["components"].items():
            data = {k: v for k, v in description.items() if k != "groups"}
            grouped, inputs = {}, {}
            for group in description["groups"]:
                values = {k: v for k, v in group.items() if k not in ("srcs", "inputs")}
                setting_id = esp_idf_digest(values)
                settings[setting_id] = values
                grouped.setdefault(setting_id, []).extend(group["srcs"])
                inputs.setdefault(setting_id, set()).update(group.get("inputs", []))
            data["groups"] = [
                {
                    "srcs": sources,
                    "settings": setting_id,
                    "inputs": sorted(inputs[setting_id]),
                }
                for setting_id, sources in grouped.items()
            ]
            component_id = esp_idf_digest(data)
            components[component_id] = data
            output["components"][key] = component_id
        packed[name] = output
    return {
        "schema": ESP_IDF_SCHEMA,
        "settings": settings,
        "components": components,
        "profiles": packed,
    }


def esp_idf_starlark_literal(value, depth=0):
    """Serialize the model's literal types; maps are canonical, lists stay ordered."""
    if type(value) is str:
        # JSON string quoting is also valid Starlark quoting. Keep Unicode as
        # text, avoiding surrogate pairs for non-BMP characters.
        value.encode("utf-8")  # Reject invalid Unicode before publishing a module.
        return json.dumps(value, ensure_ascii=False)
    if value is None or type(value) in (int, bool):
        return repr(value)
    indent = "    " * depth
    child = indent + "    "
    if type(value) is dict:
        if not all(type(key) is str for key in value):
            raise ValueError("SDK model keys must be strings")
        entries = [
            esp_idf_starlark_literal(key)
            + ": "
            + esp_idf_starlark_literal(value[key], depth + 1)
            for key in sorted(value)
        ]
        return (
            "{\n" + "".join(child + entry + ",\n" for entry in entries) + indent + "}"
            if entries
            else "{}"
        )
    if type(value) is list:
        entries = [esp_idf_starlark_literal(item, depth + 1) for item in value]
        if all(type(item) not in (dict, list) for item in value):
            return "[" + ", ".join(entries) + "]"
        return (
            "[\n" + "".join(child + entry + ",\n" for entry in entries) + indent + "]"
            if entries
            else "[]"
        )
    raise ValueError("Unsupported SDK model value: " + type(value).__name__)


def esp_idf_validate_model(model):
    if (
        not isinstance(model, dict)
        or model.get("schema") != ESP_IDF_SCHEMA
        or not isinstance(model.get("profiles"), dict)
        or not model["profiles"]
        or any(
            not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", name)
            for name in model["profiles"]
        )
    ):
        raise ValueError("Invalid generated ESP-IDF metadata")


def esp_idf_model_source(model):
    return (
        '"""Generated SDK model. No local paths, timestamps or input fingerprints."""\n\n'
        + "ESP_IDF_MODEL = "
        + esp_idf_starlark_literal(model)
        + "\n"
    )


def esp_idf_write_model(destination, model):
    """Canonical bytes are the cache identity; preserve an identical existing file."""
    encoded = esp_idf_model_source(model)
    if destination.exists() and destination.read_text(encoding="utf-8") == encoded:
        return False
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(encoded, encoding="utf-8")
    temporary.replace(destination)
    return True
