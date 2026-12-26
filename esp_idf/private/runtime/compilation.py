"""Per-unit recipes and declared input bindings for Bazel action templates.

Directory entries expose dependency membership to Starlark without reading a
recipe during analysis or action expansion. Recipe bytes contain tool arguments;
source bytes never identify an object path or an unrelated recipe.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

from esp_idf.private.common.serialization import esp_idf_write_json
from esp_idf.private.common.paths import esp_idf_expand, esp_idf_path
from esp_idf.private.common.quoting import esp_idf_write_response

from esp_idf.private.importer.source_inputs import (
    EspIdfFileInventory,
    EspIdfIncludeGraph,
    EspIdfTextualInputs,
)

from .launch import (
    esp_idf_archive_action as esp_idf_archive_action,
    esp_idf_driver as esp_idf_driver,
    esp_idf_unit_action as esp_idf_unit_action,
    esp_idf_unit_arguments,
)


# Origin: SDK components/mbedtls/esp_tee/esp_tee_mbedtls.cmake and mbedTLS's
# set_config_files_compile_definitions API.
# Rationale: these foreign macros are header File operands, not scalar strings.
# Resolve their SDK paths at the worker without changing other macro values.
_ESP_IDF_SDK_HEADER_MACROS = frozenset(("MBEDTLS_CONFIG_FILE", "TF_PSA_CRYPTO_USER_CONFIG_FILE"))


@dataclass
class EspIdfHeaderScope:
    """One ordered search context; dynamic closure remains action-local."""

    base: frozenset
    candidates: frozenset
    forced: tuple
    dynamic: frozenset | None = None


class EspIdfCompilePlan:
    def __init__(self, spec, model, roots):
        self.spec, self.roots = spec, roots
        self.output = Path(spec["output"])
        self.output.mkdir(parents=True, exist_ok=True)
        index = (
            json.loads(Path(spec["source_index"]).read_text())
            if spec.get("source_index") else None
        )
        if index is not None and index.get("schema") != 1:
            raise ValueError("Unsupported compiler source index")
        files = set()
        # Production requests distinguish File and TreeArtifact paths at analysis
        # time. The fallback keeps direct private adapter callers compatible.
        directories = spec.get("directories")
        names = [] if index is not None else spec["files"] + [spec["directory"], spec["generated"]]
        for name in names:
            path = Path(name)
            tree = name in directories if directories is not None else path.is_dir()
            if tree:
                files.update(
                    esp_idf_path(child) for child in path.rglob("*") if child.is_file()
                )
            else:
                files.add(esp_idf_path(path))
        if index is not None:
            files.update(index["files"])
        # Adapter metadata is not a compiler input, including for opaque
        # response files. It describes the source inventory, not image data.
        files.discard(spec["directory"] + "/textual_inputs.json")
        files.discard(spec["generated"] + "/textual_inputs.json")
        self.inventory = EspIdfFileInventory(files)
        self.files = self.inventory.files
        self.native_files = set()
        native_directories = set(spec.get("native_directories", []))
        for path in spec.get("native_files", []):
            tree = (
                path in native_directories
                if directories is not None
                else Path(path).is_dir()
            )
            if tree:
                self.native_files.update(self.inventory.scope(esp_idf_path(path)))
            else:
                self.native_files.add(esp_idf_path(path))
        if index is not None:
            self.native_files = set(index["native_files"])
        self.translation_units = {
            esp_idf_path(source)
            for node in spec["nodes"].values()
            for source in node.get("srcs", [])
        }
        for component in model["components"].values():
            for group in component["groups"]:
                for source in group["srcs"]:
                    if not source.startswith("$PROJECT/"):
                        self.translation_units.add(self.expand(source))
        self.lto_files = frozenset(index.get("lto_files", [])) if index is not None else frozenset()
        self.input_sets, self.header_scopes = {}, {}
        self.unit_bindings = {}
        self.opaque_link_inputs = False
        self.directories = set(index["directories"]) if index is not None else None
        self.textual = EspIdfTextualInputs(closed=index is not None)
        if index is not None:
            if set(index["textual"]) != files:
                raise ValueError("Source index textual records differ from its inventory")
            self.textual.records.update({path: [[], tuple(record), b""] for path, record in index["textual"].items()})
        snapshot = spec.get("textual_inputs")
        if index is None and snapshot and Path(snapshot).is_file():
            for logical, record in json.loads(Path(snapshot).read_text()).items():
                path = self.expand(logical)
                if path in self.files:
                    self.textual.records[path] = [
                        record[0],
                        (record[1], record[2]),
                        b"",
                    ]
        self.graph = EspIdfIncludeGraph(self.files, self.textual)
        self.dynamic_scopes = {}
        self.parents = {self.output}
        self.expansions = {}

    def expand(self, value):
        # Called during initialization, before the expansion memo exists.
        cache = getattr(self, "expansions", {})
        original = value
        if value not in cache:
            cache[original] = esp_idf_path(esp_idf_expand(value, self.roots))
        return cache[original]

    def scope(self, directory):
        return self.inventory.scope(esp_idf_path(directory))

    def includes(self, path):
        return self.textual.directives(path)

    def marker(self, path):
        parent = path.parent
        if parent not in self.parents:
            parent.mkdir(parents=True, exist_ok=True)
            self.parents.add(parent)
        # Markers contain no data. Avoid touch's failed utime probe on every
        # newly emitted File, while allowing repeated identical bindings.
        # POSIX regular-file creation mode; the worker umask still applies.
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o666)
        os.close(descriptor)

    def inputs(self, source, includes, options, candidates, split=False, defines=()):
        common, extra = self.resolve_inputs(source, includes, options, candidates, defines)
        if split:
            return [sorted(common), sorted(extra)]
        return sorted((common | extra) - {source})

    def search_inputs(self, includes, options, defines=()):
        search, forced, response = list(includes), [], False
        definitions = []
        iterator = iter(options)
        for option in iterator:
            if option == "-D":
                definitions.append(next(iterator))
            elif option.startswith("-D"):
                definitions.append(option[2:])
            elif option == "-U":
                definitions.append(next(iterator) + "=")
            elif option.startswith("-U"):
                definitions.append(option[2:] + "=")
            elif option in ("-I", "-iquote", "-isystem", "-idirafter"):
                search.append(next(iterator))
            elif option.startswith(("-iquote", "-isystem", "-idirafter")):
                prefix = next(value for value in ("-iquote", "-isystem", "-idirafter") if option.startswith(value))
                search.append(option[len(prefix):])
            elif option.startswith("-I"):
                search.append(option[2:])
            elif option in ("-include", "-imacros"):
                forced.append(next(iterator))
            elif option.startswith(("-include", "-imacros")):
                prefix = "-include" if option.startswith("-include") else "-imacros"
                forced.append(option[len(prefix):])
            elif option.startswith("@"):
                forced.append(option[1:])
                response = True
            elif option.startswith(("-specs=", "--specs=")):
                forced.append(option.split("=", 1)[1])
        macro_files = {}
        for definition in [*definitions, *defines]:
            name, _, value = definition.partition("=")
            macro_files.pop(name, None)
            if len(value) >= 2 and (value[0], value[-1]) in (("\"", "\""), ("<", ">")):
                value = value[1:-1]
            # These SDK API macros name headers outside every -I scope.
            # Match only a declared SDK File; scalar string definitions keep
            # their original bindings and values.
            if name in _ESP_IDF_SDK_HEADER_MACROS and value:
                path = esp_idf_path(value)
                if path in self.files and path.startswith(self.roots["$IDF"].rstrip("/") + "/"):
                    macro_files[name] = path
        forced += sorted(set(macro_files.values()))
        return search, forced, response, macro_files

    def header_scope(self, parent, search, forced, candidates):
        scopes = set()
        for value in candidates:
            path = self.expand(value)
            if path in self.files:
                scopes.add(path)
            else:
                children = self.scope(path)
                directory = path in self.directories if self.directories is not None else Path(path).is_dir()
                if not children and not directory:
                    raise ValueError(
                        "Header candidate has no declared producer: " + path
                    )
                scopes.update(children)
        for directory in [parent, *search]:
            if esp_idf_path(directory) == ".":
                # CcInfo's execroot quote scope exposes declared native Files
                # and explicit SDK interfaces, not the entire SDK catalog.
                scopes.update(self.native_files)
            else:
                scopes.update(self.scope(directory))
        selected = {
            file
            for file in scopes
            if not (
                file.startswith((self.spec["directory"] + "/", self.spec["generated"] + "/"))
                and Path(file).name
                in ("sdkconfig.cmake", "sdkconfig.json", "kconfig_menus.json")
            )
        } - self.translation_units
        forced_files = []
        for file in forced:
            if os.path.isabs(file):
                raise ValueError(
                    "Absolute forced compiler input is not relocatable: " + file
                )
            if file in self.files:
                selected.add(file)
                forced_files.append(file)
            else:
                match = next(
                    (
                        esp_idf_path(directory + "/" + file)
                        for directory in search
                        if esp_idf_path(directory + "/" + file) in self.files
                    ),
                    None,
                )
                if match:
                    selected.add(match)
                    forced_files.append(match)
                # Builtin names (for example stdint.h or nosys.specs) belong
                # to the complete compiler distribution. GCC validates their
                # lookup in the declared tool tree; never inspect host paths.
        return EspIdfHeaderScope(
            frozenset(selected), frozenset(scopes), tuple(forced_files)
        )

    def resolve_inputs(self, source, includes, options, candidates, defines=()):
        search, forced, response, _ = self.search_inputs(includes, options, defines)
        key = (
            str(Path(source).parent),
            tuple(search),
            tuple(forced),
            tuple(candidates),
            response,
        )
        if key not in self.header_scopes:
            self.header_scopes[key] = self.header_scope(
                key[0], search, forced, candidates
            )
        context = self.header_scopes[key]
        selected, dynamic = self.graph.roots([source, *context.forced], search)
        if dynamic:
            scope_key = (tuple(search), context.candidates)
            if scope_key not in self.dynamic_scopes:
                closure = self.graph.scope_closure(context.candidates, search)
                self.dynamic_scopes[scope_key] = closure | context.candidates
            if context.dynamic is None:
                context.dynamic = self.dynamic_scopes[scope_key] | context.base
            common = context.dynamic
        else:
            common = context.base
        if response:
            common = self.files
        return common, frozenset(selected - common - {source})

    def unit(self, source, options, includes, defines, identity, candidates=()):
        source = esp_idf_path(source)
        self.opaque_link_inputs |= any(
            option.startswith(("@", "-flto", "-ffat-lto-objects", "-fno-fat-lto-objects", "-flinker-output", "-fuse-linker-plugin", "-fplugin", "-wrapper", "--wrapper", "-B", "-specs", "--specs"))
            for option in options
        )
        if source not in self.files:
            raise ValueError("Source has no declared producer: " + source)
        self.opaque_link_inputs |= source in self.lto_files
        key = hashlib.sha256(identity.encode()).hexdigest()
        relative = "objects/" + key + "/" + Path(source).stem + ".o"
        bindings = []
        for headers in self.resolve_inputs(source, includes, options, candidates, defines):
            self.opaque_link_inputs |= bool(headers.intersection(self.lto_files))
            if not headers:
                continue
            if headers not in self.input_sets:
                self.input_sets[headers] = len(self.input_sets)
            bindings.append(self.input_sets[headers])
        self.unit_bindings[key] = bindings
        self.marker(self.output / "sources" / key / source)
        # Display the logical source path without including a sandbox path in identity.
        display = source
        for token, root in sorted(self.roots.items(), key=lambda item: -len(item[1])):
            if (
                root
                and source.startswith(root.rstrip("/") + "/")
                and token not in ("$PROJECT_NAME", "$PROJECT_VERSION")
            ):
                display = token.lstrip("$") + source[len(root) :]
                break
        recipe = dict(
            compiler=self.spec["compiler"],
            source=source,
            options=options,
            includes=includes,
            defines=defines,
            identity=identity,
            sdk=self.roots["$IDF"],
            configuration=self.roots["$GEN"],
            tool_environment=self.spec["tool_environment"],
        )
        macro_files = self.search_inputs(includes, options, defines)[3]
        if macro_files:
            recipe["macro_files"] = macro_files
            for name, path in sorted(macro_files.items()):
                self.marker(self.output / "macro_files" / key / name / path)
        esp_idf_write_json(self.output / "compile" / key / (display + ".json"), recipe)
        output = str(Path(self.spec["objects"]) / relative)
        before, after = esp_idf_unit_arguments(dict(recipe, output=output), key)
        esp_idf_write_response(
            self.output / "arguments" / "compile" / key / "before.rsp", before
        )
        esp_idf_write_response(
            self.output / "arguments" / "compile" / key / "after.rsp", after
        )
        return output

    def finish(self):
        """Factor overlapping sets without changing any compiler's File union.

        Files with the same set membership form one disjoint group. Each File
        needs one marker, rather than one per overlapping include context.
        """
        membership = {}
        for files, identity in self.input_sets.items():
            bit = 1 << identity
            for file in files:
                membership[file] = membership.get(file, 0) | bit
        groups = {}
        for file, mask in membership.items():
            groups.setdefault(mask, []).append(file)
        sets = {}
        for mask, files in groups.items():
            ordered = sorted(files)
            identity = hashlib.sha256(json.dumps(ordered, separators=(",", ":")).encode()).hexdigest()
            for file in ordered:
                self.marker(self.output / "inputs" / identity / file)
            while mask:
                bit = mask & -mask
                sets.setdefault(bit.bit_length() - 1, []).append(identity)
                mask ^= bit
        for unit, bindings in self.unit_bindings.items():
            for identity in sorted({group for binding in bindings for group in sets[binding]}):
                self.marker(self.output / "bindings" / unit / identity)

    def archive(self, name, members, member_names=None):
        key = hashlib.sha256(name.encode()).hexdigest()
        for member in members:
            relative = Path(member).relative_to(self.spec["objects"])
            self.marker(self.output / "members" / key / relative)
        recipe = dict(compiler=self.spec["compiler"], members=members, tool_environment=self.spec["tool_environment"])
        if member_names is not None:
            if len(member_names) != len(members):
                raise ValueError("Native archive member names differ from its member list")
            recipe["member_names"] = member_names
            for index, (member, native_name) in enumerate(zip(members, member_names)):
                if not native_name or Path(native_name).name != native_name or native_name in (".", "..") or "\\" in native_name or ":" in native_name:
                    raise ValueError("Invalid native archive member name: " + native_name)
                relative = Path(member).relative_to(self.spec["objects"])
                self.marker(self.output / "member_names" / key / str(index) / native_name / relative)
        esp_idf_write_json(self.output / "archive" / key / (name + ".json"), recipe)
        output = str(Path(self.spec["archives"]) / name)
        esp_idf_write_response(
            self.output / "arguments" / "archive" / key / "command.rsp",
            ["rcsD", output, *members],
        )
        return output
