"""Project linker recipes and complete native File bindings in BUILD actions."""

import json
from pathlib import Path
import re
import shutil

from esp_idf.private.common.paths import esp_idf_expand
from esp_idf.private.common.serialization import esp_idf_write_json
from esp_idf.private.importer.source_inputs import EspIdfIncludeGraph, EspIdfTextualInputs


def esp_idf_link_inputs(profile, index, sources, linker_sources, roots):
    """Select native linker inputs; opaque recipes retain the whole inventory.

    SDK/import/configuration trees remain complete inputs independently. Paths
    and lexical include metadata come exclusively from the declared inventories.
    GNU ld search ordering is conservatively approximated by every matching
    declared path, including arbitrary filename suffixes and generated scripts.
    """
    native = set(sources["native_files"])
    if index.get("opaque_link_inputs"):
        return native
    lto_files = set(sources.get("link_lto_files", sources.get("lto_files", native)))
    files = set(sources["files"])
    textual = EspIdfTextualInputs(closed=True)
    textual.records = {path: [[], tuple(record), b""] for path, record in sources["textual"].items()}
    graph = EspIdfIncludeGraph(files, textual)
    selected = set(index.get("link_inputs", []))
    selected.update(item["path"] for item in index.get("ordinary", []) if not item["internal"])
    pending = list(selected)
    libraries = set()
    pending += [esp_idf_expand(value, roots) for value in profile.get("ldgen_libraries", []) if value not in index.get("archives", {})]
    generated = profile.get("linker", {})
    # Native user flags may contain response files, scripts or plugin data. Only
    # an explicitly file-free subset permits pruning; everything else is opaque.
    for flag in index.get("linkopts", []):
        if not re.fullmatch(r"(?:-l[A-Za-z0-9_+.-]+|-pthread|-Wl,--(?:gc-sections|no-gc-sections|wrap=[A-Za-z0-9_$]+|require-defined=[A-Za-z0-9_$]+))", flag):
            return native
        if flag.startswith("-l"):
            libraries.add(flag[2:])
        elif flag == "-pthread":
            libraries.add("pthread")
    pending += [esp_idf_expand(value, roots) for value in profile.get("fragments", []) + index.get("fragments", [])]
    searches = [roots["$GEN"] + "/config"]
    for recipe in generated.values():
        pending.append(esp_idf_expand(recipe["source"], roots))
        searches += [esp_idf_expand(value, roots) for value in recipe.get("includes", [])]
    # Linker argv can name raw scripts/data in joined -T/-Wl forms. All matching
    # declared candidates are included, even if an earlier search scope wins.
    library_argument = False
    for argument in profile.get("link", []):
        for value in re.split(r"[,=]", esp_idf_expand(argument, roots)):
            if library_argument:
                libraries.add(value)
                library_argument = False
            if value in ("-l", "--library"):
                library_argument = True
            if value in ("-specs", "--specs"):
                return native
            if value.startswith(("@", "-flto", "-ffat-lto-objects")) or "plugin" in value:
                return native
            if value.startswith("-l") and len(value) > 2:
                libraries.add(value[2:])
            if value == "-pthread":
                libraries.add("pthread")
            if value.startswith(("-T", "-L", "-B")):
                value = value[2:]
            pending.extend(path for path in files if path == value or (value and not value.startswith("-") and path.endswith("/" + value)))
            if value and not value.startswith("-"):
                prefix = value.rstrip("/") + "/" if value != "." else ""
                pending.extend(path for path in native if path.startswith(prefix))
    library_files = {name[1:] if name.startswith(":") else "lib" + name + suffix for name in libraries for suffix in (".a", ".so")}
    pending.extend(path for path in files if path.rsplit("/", 1)[-1] in library_files)
    generated_names = {esp_idf_expand(value, roots) for value in generated}
    generated_names.update(recipe["output"] for recipe in generated.values())
    visited = set()
    while pending:
        path = pending.pop()
        if path in visited or path in generated_names:
            continue
        visited.add(path)
        if path not in files:
            # Missing physical recipes are diagnosed by the linker. Keep all
            # native Files available rather than inventing an undeclared root.
            return native
        if path in lto_files:
            return native
        selected.add(path)
        closure, dynamic = graph.closure(path, tuple(dict.fromkeys(searches)))
        if dynamic:
            return native
        pending.extend(closure - visited)
        references = linker_sources["references"].get(path)
        if references is None:
            raise ValueError("Link source index lacks declared File: " + path)
        names, opaque = references
        if opaque:
            return native
        for name in names:
            candidates = {value for value in files | generated_names if value == name or value.endswith("/" + name)}
            if not candidates:
                return native
            pending.extend(candidates)
    return selected & native


def esp_idf_link_plan_action(spec):
    from .build import esp_idf_load_model, esp_idf_selected_profile

    _, profile, roots = esp_idf_load_model(spec)
    index = json.loads(Path(spec["index"]).read_text())
    # Compile contexts, config values and image-conversion arguments do not
    # describe link execution. Preserve only the fields read by LinkSession.
    projected = {key: profile.get(key, default) for key, default in {
        "link": [], "link_owners": [], "components": {}, "sdk_components": {},
        "linker": {}, "fragments": [], "ldgen_libraries": [], "ldgen": {},
    }.items()}
    projected["components"] = {key: True for key in projected["components"]}
    projected["sdk_components"] = {key: {"root": node["root"]} for key, node in projected["sdk_components"].items()}
    selected_profile = esp_idf_selected_profile(projected, index["selected"], index["archives"])
    sources = json.loads(Path(spec["source_index"]).read_text())
    linker_sources = json.loads(Path(spec["link_source_index"]).read_text())
    if sources.get("schema") != 1 or linker_sources.get("schema") != 1:
        raise ValueError("Unsupported link input index")
    inputs = esp_idf_link_inputs(selected_profile, index, sources, linker_sources, roots)
    output = Path(spec["output"])
    esp_idf_write_json(output / "recipe.json", dict(
        link_profile=projected, execution_roots=roots, index_data=index,
        archives=spec["archives"], elf=spec["elf"], map=spec["map"],
        compiler=spec["compiler"], tool_environment=spec["tool_environment"],
    ))
    for path in sorted(inputs):
        marker = output / "inputs" / path
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_bytes(b"")


def esp_idf_link_outputs_action(spec):
    for field in ("elf", "map"):
        output = Path(spec[field])
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(spec["linked"]) / output.name, output)
