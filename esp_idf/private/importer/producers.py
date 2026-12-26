"""Output-addressed native CMake producers, projected from one Ninja snapshot."""

import hashlib
import os
import json
from pathlib import Path

if __package__:
    from .host_tools import esp_idf_split_command
else:
    from host_tools import esp_idf_split_command


def esp_idf_command_sequence(command, build, paths):
    """Decode CMake's ordered command chain without invoking an ambient shell."""
    # Split only unquoted control operators; quoted &&/semicolons are data.
    if os.name == "nt" and command.lower().startswith("cmd.exe /c "):
        command = command[len("cmd.exe /c "):]
        if command.startswith('"') and command.endswith('"'):
            command = command[1:-1]
    chunks, quote, escaped, begin, cursor = [], "", False, 0, 0
    while cursor < len(command):
        char = command[cursor]
        if escaped:
            escaped = False
        elif char == "\\" and os.name != "nt" and quote != "'":
            escaped = True
        elif char in ("'", '"'):
            if not quote:
                quote = char
            elif quote == char:
                quote = ""
        elif not quote and char in ";&|<>":
            if command[cursor:cursor + 2] != "&&":
                raise ValueError("Unsupported native producer shell syntax: " + command)
            chunks.append(command[begin:cursor])
            cursor += 1
            begin = cursor + 1
        elif quote != "'" and (char == "`" or command[cursor:cursor + 2] == "$("):
            raise ValueError("Unsupported native producer substitution: " + command)
        cursor += 1
    if quote or escaped:
        raise ValueError("Unterminated native producer command: " + command)
    chunks.append(command[begin:])
    commands = [esp_idf_split_command(chunk) for chunk in chunks]
    if any(not args for args in commands):
        raise ValueError("Empty native producer command: " + command)
    directory, result = build, []
    for args in commands:
        if args[0] == "cd":
            if os.name == "nt" and len(args) == 3 and args[1].lower() == "/d":
                args = [args[0], args[2]]
            if len(args) != 2:
                raise ValueError("Unsupported native producer directory: " + repr(args))
            directory = Path(args[1]) if Path(args[1]).is_absolute() else directory / args[1]
            continue
        executable = paths.normalize(args[0])
        if executable not in ("$PYTHON", "$CMAKE"):
            raise ValueError("Undeclared native producer executable: " + args[0])
        if executable == "$PYTHON" and any(Path(arg).name in ("espsecure.py", "espsecure") or arg == "sign-data" for arg in args):
            raise ValueError("Native signing requires an explicit supported signing contract")
        normalized = [executable] + [paths.normalize(arg) for arg in args[1:]]
        # SDK components/fatfs/project_include.cmake omits this option for
        # PRESERVE_TIME. fatfsgen reads host ctime, which is not a Bazel File
        # digest input. The publication planner must bind explicit metadata.
        command = dict(argv=normalized, cwd=paths.normalize(str(directory)))
        if executable == "$PYTHON" and len(normalized) > 1 and normalized[1] in (
            "$IDF/components/fatfs/fatfsgen.py", "$IDF/components/fatfs/wl_fatfsgen.py"
        ) and "--use_default_datetime" not in normalized:
            command["file_metadata"] = True
        result.append(command)
    if not result:
        raise ValueError("Native producer contains no command")
    return result


class EspIdfProducerGraph:
    """Resolve actual output/phony dependencies; never select by script basename."""

    def __init__(self, build, paths, edges, linker_outputs=()):
        self.build, self.paths = build, paths
        self.linker_outputs = set(linker_outputs)
        self.edges, self.recipes, self.visiting, self.resolved, self.ordering = {}, {}, set(), {}, {}
        self.object_directories = set()
        for edge in edges:
            directory = edge.get("variables", {}).get("OBJECT_DIR") if "_COMPILER__" in edge["rule"] else None
            directory_path = Path(os.path.abspath(Path(directory) if Path(directory).is_absolute() else build / directory)) if directory else None
            directory = self.logical(directory) if directory else None
            for output in edge["outputs"]:
                path = Path(os.path.abspath(Path(output) if Path(output).is_absolute() else build / output))
                if (
                    edge["rule"] == "phony"
                    and not any(edge.get(field) for field in ("inputs", "implicit", "order_only", "validations"))
                    and not edge.get("variables", {}).get("COMMAND")
                    and not path.is_relative_to(build)
                ):
                    # CMake emits empty source sentinels for regeneration, including
                    # its own module templates. They produce no File. A real use
                    # still passes through logical() and explicit input binding.
                    continue
                key = self.logical(output)
                if directory and directory.startswith("$GEN/") and path.is_relative_to(directory_path):
                    self.object_directories.add(directory)
                if key in self.edges and self.edges[key] is not edge:
                    raise ValueError("Duplicate native producer: " + key)
                self.edges[key] = edge

    def logical(self, value):
        path = Path(value)
        return self.paths.normalize(os.path.abspath(path if path.is_absolute() else self.build / path))

    def resolve(self, logical):
        if logical in self.resolved:
            return self.resolved[logical]
        if logical in self.recipes:
            return [logical]
        if logical in self.visiting:
            raise ValueError("Cyclic native producer: " + logical)
        edge = self.edges.get(logical)
        if edge is None:
            if logical.startswith("$GEN/") and not Path(self.build / logical.removeprefix("$GEN/")).is_file():
                raise ValueError("Missing native producer: " + logical)
            return []
        self.visiting.add(logical)
        dependencies = []
        for field in ("inputs", "implicit", "order_only", "validations"):
            for name in edge.get(field, []):
                value = self.logical(name)
                if value != logical:
                    dependencies += self.compile_dependencies(value) if field == "order_only" else self.resolve(value)
        if edge["rule"] == "phony":
            result = list(dict.fromkeys(dependencies))
        elif edge["rule"] == "CUSTOM_COMMAND":
            outputs = list(dict.fromkeys(self.logical(name) for name in edge["outputs"]))
            if any(not value.startswith("$GEN/") or "/../" in value for value in outputs):
                raise ValueError("Native producer output escapes build directory: " + repr(outputs))
            recipe = dict(outputs=outputs, commands=esp_idf_command_sequence(edge["variables"].get("COMMAND", ""), self.build, self.paths), dependencies=list(dict.fromkeys(dependencies)), inputs=[])
            for name in edge["inputs"] + edge.get("implicit", []) + edge.get("order_only", []) + edge.get("validations", []):
                value = self.logical(name)
                if value not in self.edges:
                    recipe["inputs"].append(value)
            for output in outputs:
                self.recipes[output] = recipe
            result = [logical]
        else:
            raise ValueError("Unsupported native producer dependency: " + logical + " (" + edge["rule"] + ")")
        self.visiting.remove(logical)
        self.resolved[logical] = result
        return result

    def compile_dependencies(self, logical, visiting=None):
        """Project generation ordering without importing compiler/linker work.

        CMake's object-order phony DAG can contain whole target dependencies.
        Those compilation/link stages and the model's linker-script outputs belong
        to Bazel's own compilation/link actions.
        A custom generator consuming Files from such stages remains unsupported.
        """
        if logical in self.linker_outputs:
            return []
        if logical in self.ordering:
            return self.ordering[logical]
        edge = self.edges.get(logical)
        if edge is None:
            directory = self.build / logical.removeprefix("$GEN/")
            if (
                visiting is not None
                and logical in self.object_directories
                and directory.is_dir()
                and directory.resolve().is_relative_to(self.build.resolve())
            ):
                # Object-order phony aliases can depend on directories created
                # by CMake itself. They order no generated File. Do not memoize
                # this contextual result: a direct generator File dependency
                # must still pass through resolve() and fail for a directory.
                return []
            return self.resolve(logical)
        if "_COMPILER__" in edge["rule"] or "_LINKER__" in edge["rule"]:
            self.ordering[logical] = []
            return []
        if edge["rule"] != "phony":
            return self.resolve(logical)
        visiting = set() if visiting is None else visiting
        if logical in visiting:
            raise ValueError("Cyclic native producer ordering: " + logical)
        visiting.add(logical)
        roots = []
        for name in edge["inputs"] + edge.get("implicit", []) + edge.get("order_only", []) + edge.get("validations", []):
            value = self.logical(name)
            if value != logical:
                roots += self.compile_dependencies(value, visiting)
        visiting.remove(logical)
        self.ordering[logical] = list(dict.fromkeys(roots))
        return self.ordering[logical]

    def project(self, sources):
        for source in sources:
            self.resolve(source)
        return {key: self.recipes[key] for key in sorted(self.recipes)}

    def bind_publication_output(self, logical, targets):
        """Bind a registered File written by a CMake utility command.

        add_custom_target has a Ninja command sentinel, not a file output. The
        SDK's explicit flash registration supplies the actual output contract.
        Match its exact operand in one utility command; never select by script,
        partition name or target-name convention. Ambiguous bindings fail.
        """
        if logical in self.edges or not logical.startswith("$GEN/"):
            return
        sentinels = set()
        for target in targets:
            if target["type"] == "UTILITY":
                directory = target.get("paths", {}).get("build", ".")
                sentinels.add(self.logical(str(Path(directory) / "CMakeFiles" / target["name"])))
        candidates = []
        seen = set()
        for output, edge in self.edges.items():
            if output not in sentinels or edge["rule"] != "CUSTOM_COMMAND" or id(edge) in seen:
                continue
            seen.add(id(edge))
            words = esp_idf_split_command(edge["variables"].get("COMMAND", ""))
            operands = []
            for value in words[1:]:
                try:
                    operands.append(self.paths.normalize(value.split("=", 1)[-1]))
                except ValueError:
                    # Other utility targets can contain operator paths. Their
                    # commands are irrelevant; resolve() validates a selected one.
                    continue
            if logical in operands:
                candidates.append(edge)
        if len(candidates) > 1:
            raise ValueError("Ambiguous native publication producer: " + logical)
        if candidates:
            # The utility's sentinel is not a regular output. Only the File
            # explicitly registered for publication belongs to this recipe.
            self.edges[logical] = dict(candidates[0], outputs=[logical.removeprefix("$GEN/")])


def esp_idf_producer_closure(recipes, outputs):
    """Project one demand from the shared output index, including multi-outputs."""
    selected, pending = set(), list(outputs)
    while pending:
        output = pending.pop()
        if output in selected:
            continue
        if output not in recipes:
            raise ValueError("Missing native producer binding: " + output)
        selected.add(output)
        pending += recipes[output]["dependencies"] + recipes[output]["outputs"]
    return {output: recipes[output] for output in sorted(selected)}


def esp_idf_sdk_flash_policy(name):
    """Translate SDK registration roles into generic binding/placement contracts."""
    if name in ("app", "bootloader"):
        return dict(binding="image", role=name)
    if name in ("partition_table", "partition-table"):
        return dict(binding="producer", role="layout")
    validation = dict(size="bounded", types=[1])
    if name in ("otadata", "ota_data"):
        validation = dict(size="exact", types=[1], subtypes=[0])
    return dict(binding="producer", role="flash", validation=validation)


def esp_idf_native_producers(build, paths, snapshot, profile):
    """Build one native output index; semantic bindings select independent demands."""
    graph = EspIdfProducerGraph(build, paths, snapshot.edges, profile.get("linker", {}))
    compile_roots = [source for component in profile["components"].values() for group in component["groups"] for source in group["srcs"] if source.startswith("$GEN/")]
    for edge in snapshot.edges:
        if "_COMPILER__" in edge["rule"]:
            for name in edge.get("order_only", []):
                logical = graph.logical(name)
                if logical in graph.edges and graph.edges[logical]["rule"] == "phony":
                    compile_roots += graph.compile_dependencies(logical)
    graph.project(compile_roots)
    compile_roots = sorted(graph.recipes)
    artifacts = []
    manifest_path = build / "flasher_args.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for offset, filename in manifest["flash_files"].items():
            entries = [(name, item) for name, item in manifest.items() if isinstance(item, dict)
                and item.get("file") == filename and int(item.get("offset", "-1"), 0) == int(offset, 0)]
            if len(entries) != 1 or entries[0][1].get("encrypted") not in ("true", "false", True, False):
                raise ValueError("Missing/ambiguous native flash entry for " + filename)
            name, entry = entries[0]
            artifact = dict(name=name, output=graph.logical(filename), offset=int(offset, 0),
                encrypted=entry["encrypted"] in ("true", True), **esp_idf_sdk_flash_policy(name))
            if artifact["binding"] == "producer":
                if artifact["encrypted"]:
                    raise ValueError("Encrypted native publication requires an explicit supported encryption contract")
                graph.bind_publication_output(artifact["output"], getattr(snapshot, "targets", {}).values())
                if artifact["output"] not in graph.edges:
                    # A registered source File is a binding, not a native build target.
                    artifact["binding"] = "file"
                    artifact["source"] = artifact["output"]
                    artifact["output"] = "$GEN/native_files/" + hashlib.sha256(artifact["source"].encode()).hexdigest() + "/" + Path(filename).name
                else:
                    graph.resolve(artifact["output"])
            artifacts.append(artifact)
    table_target = graph.logical("partition_table_bin")
    if table_target in graph.edges:
        outputs = graph.resolve(table_target)
        layouts = [item for item in artifacts if item["role"] == "layout"]
        if not layouts:
            # Nonstandard output names are valid: the SDK command's operands bind
            # the CSV and binary, not a filename suffix.
            operands = [(argv[argv.index("--") + 1], argv[argv.index("--") + 2])
                for output in outputs for command in graph.recipes[output]["commands"]
                for argv in [command["argv"]] if "--" in argv and len(argv) > argv.index("--") + 2]
            operands = list(dict.fromkeys(operands))
            if len(operands) != 1:
                raise ValueError("Missing/ambiguous native partition-table binding")
            artifacts.append(dict(name="partition_table", role="layout", binding="producer", source=operands[0][0], output=operands[0][1]))
    for artifact in artifacts:
        if artifact["role"] != "layout" or artifact["binding"] != "producer":
            continue
        recipe = graph.recipes[artifact["output"]]
        csvs = [argv[argv.index("--") + 1] for command in recipe["commands"] for argv in [command["argv"]]
            if "--" in argv and len(argv) > argv.index("--") + 2 and argv[argv.index("--") + 2] == artifact["output"]]
        if len(csvs) != 1:
            raise ValueError("Missing/ambiguous native partition CSV binding")
        artifact["source"] = csvs[0]
    profile["native_producers"] = {key: graph.recipes[key] for key in sorted(graph.recipes)}
    profile["producer_roots"] = dict(compile=compile_roots)
    profile["artifacts"] = sorted(artifacts, key=lambda item: (item.get("offset", -1), item["role"], item["output"]))
