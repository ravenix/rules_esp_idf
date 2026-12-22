"""Canonical compiler-visible inventories, independent of source body bytes."""

import json
from pathlib import Path

from esp_idf.private.common.paths import esp_idf_expand, esp_idf_path
from esp_idf.private.common.serialization import esp_idf_write_json
from esp_idf.private.importer.source_inputs import EspIdfFileInventory, EspIdfTextualInputs


def esp_idf_source_index_action(spec):
    model = json.loads(Path(spec["model"]).read_text()) if spec.get("model") else {}
    roots = dict(model.get("execution_roots", {}))
    if spec.get("generated"):
        roots["$GEN"] = spec["generated"]
    base = json.loads(Path(spec["base_index"]).read_text()) if spec.get("base_index") else {}
    if base and base.get("schema") != 1:
        raise ValueError("Unsupported SDK source index")
    if base and (set(base["files"]) != set(base["textual"]) or set(base["files"]) != set(base["linker_references"])):
        raise ValueError("SDK source index lacks complete textual records")
    trees = set(spec["directories"])
    files, directories = set(base.get("files", [])), set(base.get("directories", [])) | trees
    for name in spec["files"] + [spec[key] for key in ("directory", "generated") if spec.get(key)]:
        path = Path(name)
        if name in trees:
            for child in path.rglob("*"):
                if child.is_file():
                    files.add(esp_idf_path(child))
                elif child.is_dir():
                    directories.add(esp_idf_path(child))
        else:
            files.add(esp_idf_path(path))
    files.difference_update(
        spec[key] + "/textual_inputs.json"
        for key in ("directory", "generated") if spec.get(key)
    )
    # Regular File inventories authorize their lexical parent scopes too. No
    # source tree is searched to discover additional project inputs.
    for name in files:
        parent = Path(name).parent
        while esp_idf_path(parent) not in directories:
            directories.add(esp_idf_path(parent))
            if parent == parent.parent:
                break
            parent = parent.parent
    inventory = EspIdfFileInventory(files)
    native = set()
    native_trees = set(spec.get("native_directories", []))
    for name in spec.get("native_files", []):
        native.update(inventory.scope(name) if name in native_trees else [name])
    if not native.issubset(files):
        raise ValueError("Native inventory contains undeclared Files")
    textual = EspIdfTextualInputs()
    base_lto, base_binary_lto = set(base.get("lto_files", [])), set(base.get("link_lto_files", []))
    for path, directives in base.get("textual", {}).items():
        textual.records[path] = [[], tuple(directives), b"", base["linker_references"][path],
                                 2 if path in base_binary_lto else int(path in base_lto)]
    snapshot = json.loads(Path(spec["textual_inputs"]).read_text()) if spec.get("textual_inputs") else {}
    for logical, record in snapshot.items():
        path = esp_idf_path(esp_idf_expand(logical, roots))
        if path in files and path not in textual.records:
            if len(record) > 4 and type(record[4]) is int:
                textual.records[path] = [record[0], (record[1], record[2]), b"", record[3], record[4]]

    directives = {path: textual.directives(path) for path in sorted(files)}
    result = dict(
        schema=1,
        files=sorted(files),
        directories=sorted(directories),
        native_files=sorted(native),
        lto_files=[path for path in sorted(files) if textual.records[path][4]],
        link_lto_files=[path for path in sorted(files) if textual.records[path][4] == 2],
        textual=directives,
    )
    if spec.get("static"):
        result["linker_references"] = {path: textual.records[path][3] for path in sorted(files)}
    esp_idf_write_json(spec["output"], result)

    if spec.get("link_index"):
        esp_idf_write_json(spec["link_index"], dict(schema=1, references={path: textual.records[path][3] for path in sorted(files)}))
