"""Action-graph comparisons for query-only cache probes; no execution claims."""

from collections import Counter
from functools import lru_cache
import hashlib
import json
from pathlib import Path


class EspIdfGraph:
    def __init__(self, file):
        data = json.loads(Path(file).read_text())
        fragments = {item["id"]: item for item in data["pathFragments"]}

        @lru_cache(None)
        def path(key):
            item = fragments[key]
            return (
                path(item["parentId"]) + "/" if item.get("parentId") else ""
            ) + item["label"]

        self.paths = {
            item["id"]: path(item["pathFragmentId"]) for item in data["artifacts"]
        }
        # A small projection for boundary assertions; full paths/sets remain available
        # to dependency cones and structural fingerprints.
        self.boundary_ids = {
            identifier
            for identifier, name in self.paths.items()
            if name.endswith(
                (
                    ".c",
                    ".cc",
                    ".cpp",
                    ".csv",
                    "/sdkconfig.common",
                    "/sdkconfig.factory",
                    "/sdkconfig.ota",
                )
            )
            or (name.startswith("bazel-out/") and name.endswith(".a"))
        }
        self.actions = data["actions"]
        self.targets = {item["id"]: item["label"] for item in data.get("targets", [])}
        self.sets = {item["id"]: item for item in data.get("depSetOfFiles", [])}
        self.producers = {
            value: i
            for i, action in enumerate(self.actions)
            for value in action.get("outputIds", [])
        }

    def reachable(self, publication):
        artifacts = [key for key, path in self.paths.items() if publication in path]
        seen, seen_sets, actions = set(), set(), set()
        while artifacts:
            key = artifacts.pop()
            if key in seen:
                continue
            seen.add(key)
            producer = self.producers.get(key)
            if producer is None or producer in actions:
                continue
            actions.add(producer)
            pending = list(self.actions[producer].get("inputDepSetIds", []))
            while pending:
                value = pending.pop()
                if value in seen_sets:
                    continue
                seen_sets.add(value)
                node = self.sets[value]
                artifacts.extend(node.get("directArtifactIds", []))
                pending.extend(node.get("transitiveDepSetIds", []))
        return actions

    @staticmethod
    def source(action):
        args = action.get("arguments", [])
        return args[args.index("-c") + 1] if "-c" in args else None

    def compiles(self, publication=None, source=None):
        indices = (
            self.reachable(publication) if publication else range(len(self.actions))
        )
        return {
            i
            for i in indices
            if self.actions[i]["mnemonic"] == "CppCompile"
            and (source is None or self.source(self.actions[i]) == source)
        }

    def records(self, indices=None, mnemonics=("CppCompile",)):
        # This compares declared input DAGs without file contents. Structural
        # differences are deliberately visible even if leaf sets might be equal.
        @lru_cache(None)
        def inputs(key):
            node = self.sets[key]
            value = [
                sorted(self.paths[item] for item in node.get("directArtifactIds", [])),
                sorted(inputs(child) for child in node.get("transitiveDepSetIds", [])),
            ]
            return hashlib.sha256(json.dumps(value).encode()).hexdigest()

        result = {}
        for i in range(len(self.actions)) if indices is None else indices:
            action = self.actions[i]
            if action["mnemonic"] not in mnemonics:
                continue
            outputs = tuple(self.paths[item] for item in action.get("outputIds", []))
            if outputs in result:
                raise ValueError("Duplicate action outputs: " + repr(outputs))
            result[outputs] = (
                action.get("actionKey"),
                tuple(action.get("arguments", [])),
                tuple(
                    sorted(
                        (v["key"], v.get("value", ""))
                        for v in action.get("environmentVariables", [])
                    )
                ),
                tuple(sorted(inputs(key) for key in action.get("inputDepSetIds", []))),
                action.get("executionPlatform"),
            )
        return result

    def counts(self):
        esp_idf_reachable = self.reachable("/bin/first_package/") | self.reachable(
            "/bin/second_package/"
        )
        return {
            "configured": dict(Counter(a["mnemonic"] for a in self.actions)),
            "reachable": dict(
                Counter(self.actions[i]["mnemonic"] for i in esp_idf_reachable)
            ),
        }

    def python_preparations(self, indices=None):
        """Map prepared package scripts to their output configurations.

        Compare within one worker/runtime consumer. Package repository identities
        keep different lock snapshots and Python versions separate.
        """
        variants = {}
        for index in range(len(self.actions)) if indices is None else indices:
            action = self.actions[index]
            if action["mnemonic"] != "PyVenvRewriteBin":
                continue
            for identifier in action.get("outputIds", []):
                path = self.paths[identifier].split("/", 3)
                if len(path) == 4 and path[0] == "bazel-out" and path[2] == "bin":
                    variants.setdefault(path[3], set()).add(path[1])
        return {
            path: sorted(configurations)
            for path, configurations in sorted(variants.items())
        }

    @lru_cache(None)
    def _esp_idf_reverse_edges(self):
        # Compiler trees contribute many source headers but very few generated
        # artifacts. Index generated edges once; scan source memberships only
        # for the requested files instead of retaining millions of reverse edges.
        produced = set(self.producers)
        direct, parents, consumers = {}, {}, {}
        for identifier, node in self.sets.items():
            for artifact in produced.intersection(node.get("directArtifactIds", [])):
                direct.setdefault(artifact, []).append(identifier)
            for child in node.get("transitiveDepSetIds", []):
                parents.setdefault(child, []).append(identifier)
        for index, action in enumerate(self.actions):
            for identifier in action.get("inputDepSetIds", []):
                consumers.setdefault(identifier, []).append(index)
        return direct, parents, consumers

    def affected(self, filenames):
        """Declared dependency cone, before execution-time header discovery."""
        direct, parents, consumers = self._esp_idf_reverse_edges()
        wanted = {
            identifier for identifier, path in self.paths.items() if path in filenames
        }
        if not wanted:
            return set()
        pending = [
            ("set", identifier)
            for identifier, node in self.sets.items()
            if wanted.intersection(node.get("directArtifactIds", []))
        ]
        seen, actions = set(), set()
        while pending:
            kind, identifier = pending.pop()
            if (kind, identifier) in seen:
                continue
            seen.add((kind, identifier))
            if kind == "artifact":
                pending.extend(("set", item) for item in direct.get(identifier, []))
            elif kind == "set":
                pending.extend(("set", item) for item in parents.get(identifier, []))
                pending.extend(
                    ("action", item) for item in consumers.get(identifier, [])
                )
            else:
                actions.add(identifier)
                pending.extend(
                    ("artifact", item)
                    for item in self.actions[identifier].get("outputIds", [])
                )
        return actions

    def native(self, action):
        label = self.targets[action["targetId"]]
        return (
            label.startswith(("//app/", "//app:"))
            and not label.startswith("//app/neutral:")
        ) or ("esp_idf_build//contexts/" in label)

    @lru_cache(None)
    def input_ids(self, identifier):
        node = self.sets[identifier]
        result = set(node.get("directArtifactIds", []))
        for child in node.get("transitiveDepSetIds", []):
            result.update(self.input_ids(child))
        return frozenset(result)

    def inputs(self, action):
        return {
            self.paths[item]
            for identifier in action.get("inputDepSetIds", [])
            for item in self.input_ids(identifier)
        }

    @lru_cache(None)
    def boundary_input_ids(self, identifier):
        node = self.sets[identifier]
        result = self.boundary_ids.intersection(node.get("directArtifactIds", []))
        for child in node.get("transitiveDepSetIds", []):
            result.update(self.boundary_input_ids(child))
        return frozenset(result)

    def boundary_inputs(self, action):
        """Inspect source/archive/CSV boundaries without flattening compiler trees."""
        return {
            self.paths[item]
            for identifier in action.get("inputDepSetIds", [])
            for item in self.boundary_input_ids(identifier)
        }
