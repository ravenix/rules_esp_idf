"""Compare image actions in two unfiltered aquery snapshots, without execution.

Use --before-model/--after-model with the corresponding generated data.bzl.
Reports configured and artifact-reachable work separately. Action keys alone do
not contain input file contents and therefore do not establish cache hits.
"""

import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from tests.support.cache_graph import EspIdfGraph


def esp_idf_read_model(path):
    if str(path).endswith(".json"):
        return json.loads(Path(path).read_text())
    for node in ast.parse(Path(path).read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id in ("ESP_IDF_MODEL", "LOCK")
            for target in node.targets
        ):
            return ast.literal_eval(node.value)
    raise ValueError("Missing ESP-IDF model declaration: " + str(path))


def esp_idf_normalizer(model):
    roots = {}
    for token, label in model["source_roots"].items():
        repository, tail = label.split("//", 1)
        package, parent = tail.split(":", 1)
        roots[
            "external/"
            + repository.lstrip("@")
            + "/"
            + (package + "/" if package else "")
            + parent
        ] = token + "/"
    contexts = {}
    for key, name in model["contexts"].items():
        profile = model["profiles"][name]
        digest = hashlib.sha256(
            json.dumps(profile["config_values"], sort_keys=True).encode()
        ).hexdigest()[:16]
        contexts[key] = "project_" + digest

    def normalize(value):
        for root in sorted(roots, key=len, reverse=True):
            value = re.sub(
                re.escape(root.rstrip("/")) + r"(?=/|=|$)",
                lambda _: roots[root].rstrip("/"),
                value,
            )
        for key, context in contexts.items():
            value = value.replace(
                "/contexts/" + key + "/", "/contexts/" + context + "/"
            )
            value = value.replace(
                "/contexts/" + key + ":", "/contexts/" + context + ":"
            )
        value = re.sub(r"bazel-out/[^/]+/(bin|genfiles)", r"$OUT/\1", value)
        return re.sub(
            r"_objects_(?:[0-9a-f]{64}|[0-9]+)(?:_[0-9a-f]{64})*(?=[:/]|$)",
            "_objects_GROUP",
            value,
        )

    return normalize


def esp_idf_publication_actions(graph):
    selected = set()
    for kind in ("factory", "ota"):
        actions = graph.reachable("/bin/app/esp32c5_" + kind + "_image/")
        if not actions:
            raise ValueError(
                "Missing publication actions: supply unfiltered aquery output"
            )
        selected.update(actions)
    return selected


def esp_idf_compile_records(graph, selected, normalize):
    result = Counter()
    for index in selected:
        action = graph.actions[index]
        if action["mnemonic"] != "CppCompile" or not graph.native(action):
            continue
        arguments = action["arguments"]
        # Output/dependency file names change during the migration. Their actual
        # stability is checked separately by the isolated-change matrix.
        outputs = {graph.paths[item] for item in action.get("outputIds", [])}
        flags, skip = [], False
        for value in arguments:
            if skip:
                skip = False
            elif value in ("-o", "-MF"):
                skip = True
            elif (
                value.startswith("-frandom-seed=") and value.split("=", 1)[1] in outputs
            ):
                flags.append("-frandom-seed=$OBJECT_OUTPUT")
            else:
                flags.append(normalize(value))
        owner = normalize(graph.targets[action["targetId"]])
        result[(owner, normalize(graph.source(action)), tuple(flags))] += 1
    return result


def esp_idf_counts(graph, selected):
    result = Counter()
    for index in selected:
        action = graph.actions[index]
        if action["mnemonic"] != "CppCompile":
            continue
        source = graph.source(action) or ""
        kind = (
            "native"
            if graph.native(action)
            else "neutral_libraries"
            if "neutral" in source or source.endswith(".pb.c")
            else "host_other"
        )
        result[kind] += 1
    return dict(result)


def esp_idf_codegen_records(records):
    """Keep code generation options; report include-search changes separately."""
    result = Counter()
    for (owner, source, arguments), count in records.items():
        flags, skip = [], False
        for value in arguments:
            if skip:
                skip = False
            elif value in ("-I", "-isystem", "-iquote", "-idirafter"):
                skip = True
            elif not value.startswith(("-I", "-isystem", "-iquote", "-idirafter")):
                flags.append(value)
        result[(owner, source, tuple(flags))] += count
    return result


def esp_idf_compare(before, after, before_model, after_model):
    old, new = EspIdfGraph(before), EspIdfGraph(after)
    old_selected, new_selected = (
        esp_idf_publication_actions(old),
        esp_idf_publication_actions(new),
    )
    old_records = esp_idf_compile_records(
        old, old_selected, esp_idf_normalizer(esp_idf_read_model(before_model))
    )
    new_records = esp_idf_compile_records(
        new, new_selected, esp_idf_normalizer(esp_idf_read_model(after_model))
    )
    removed, added = old_records - new_records, new_records - old_records

    def sources(records):
        result = Counter()
        for (owner, source, _), count in records.items():
            result[(owner, source)] += count
        return result

    return {
        "native_codegen_flags_equal": esp_idf_codegen_records(old_records)
        == esp_idf_codegen_records(new_records),
        "native_sources_equal": sources(old_records) == sources(new_records),
        "before": {
            "configured": esp_idf_counts(old, range(len(old.actions))),
            "reachable": esp_idf_counts(old, old_selected),
        },
        "after": {
            "configured": esp_idf_counts(new, range(len(new.actions))),
            "reachable": esp_idf_counts(new, new_selected),
        },
        "native_compile_semantics_equal": old_records == new_records,
        "removed_or_changed_native": sum(removed.values()),
        "added_or_changed_native": sum(added.values()),
        "examples": {
            "before": [list(key[:2]) for key in list(removed)[:5]],
            "after": [list(key[:2]) for key in list(added)[:5]],
        },
    }


def esp_idf_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("--before-model", required=True)
    parser.add_argument("--after-model", required=True)
    args = parser.parse_args()
    report = esp_idf_compare(
        args.before, args.after, args.before_model, args.after_model
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["native_sources_equal"] or not report["native_codegen_flags_equal"]:
        raise SystemExit(1)


if __name__ == "__main__":
    esp_idf_main()
