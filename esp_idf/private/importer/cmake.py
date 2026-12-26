"""CMake metadata projection for BUILD-owned configuration."""

import json
import re
from pathlib import Path

if __package__:
    from .build_system import EspIdfCmakeV2
    from .common import ESP_IDF_COMPILE_PREFIX, esp_idf_digest
    from .harness import EspIdfCmakeHarness
    from .host_tools import esp_idf_split_command
    from .ninja import (
        esp_idf_command_arguments,
        esp_idf_ninja_edges,
        esp_idf_option,
        esp_idf_response_arguments,
        esp_idf_sdk_owner,
    )
    from .rendering import esp_idf_cmake_quote as esp_idf_cmake_quote
else:  # Direct repository-tool invocation.
    from build_system import EspIdfCmakeV2
    from common import ESP_IDF_COMPILE_PREFIX, esp_idf_digest
    from harness import EspIdfCmakeHarness
    from host_tools import esp_idf_split_command
    from ninja import (
        esp_idf_command_arguments,
        esp_idf_ninja_edges,
        esp_idf_option,
        esp_idf_response_arguments,
        esp_idf_sdk_owner,
    )
    from rendering import esp_idf_cmake_quote as esp_idf_cmake_quote


def _esp_idf_empty_executable_source(edge, build):
    """Recognize v1's empty executable placeholder, including Ninja aliases."""
    outputs = {
        Path(value) if Path(value).is_absolute() else build / value
        for value in edge["outputs"]
    }
    if len(outputs) != 1:
        return False
    output = next(iter(outputs))
    if not re.fullmatch(r"project_elf_src_[A-Za-z0-9_]+\.c", output.name):
        return False
    command = esp_idf_split_command(edge["variables"].get("COMMAND", ""))
    if command[:1] == ["cd"]:
        prefix = 3 if command[1:2] == ["/D"] else 2
        if (
            len(command) < prefix + 1
            or Path(command[prefix - 1]) != build
            or command[prefix] != "&&"
        ):
            return False
        command = command[prefix + 1 :]
    return (
        len(command) == 4
        and Path(command[0]).name in ("cmake", "cmake.exe")
        and command[1:3] == ["-E", "touch"]
        and Path(command[3]) == output
    )


def _esp_idf_linker_preprocessor_arguments(arguments, build):
    if any(
        x.replace("\\", "/").endswith(
            ("/linker_script_preprocessor.cmake", "/linker_script_generator.cmake")
        )
        for x in arguments
    ):
        values = dict(
            x[2:].split("=", 1) for x in arguments if x.startswith("-D") and "=" in x
        )
        if any(
            x.replace("\\", "/").endswith("/linker_script_generator.cmake")
            for x in arguments
        ):
            if set(values) != {"CC", "SOURCE", "TARGET", "CONFIG_DIR", "LD_DIR"}:
                raise ValueError(
                    "Unsupported classic linker preprocessor arguments: " + repr(values)
                )
        return values
    if "-E" not in arguments or "-x" not in arguments:
        return None
    command = arguments
    if command[:1] == ["cd"]:
        prefix = 3 if command[1:2] == ["/D"] else 2
        directory = Path(command[prefix - 1]) if len(command) > prefix else None
        if (
            directory is None
            or (directory != build and build not in directory.parents)
            or command[prefix] != "&&"
        ):
            raise ValueError(
                "Unsupported linker preprocessor working directory: " + repr(command)
            )
        command = command[prefix + 1 :]
    if (
        len(command) != 13
        or not Path(command[0]).name.removesuffix(".exe").endswith("-gcc")
        or command[1:7] != ["-C", "-P", "-x", "c", "-E", "-o"]
        or command[8] != "-I"
        or command[10] != "-I"
        or not command[7].endswith(".ld")
        or not command[12].endswith(".ld.in")
    ):
        raise ValueError(
            "Unsupported direct linker preprocessor command: " + repr(command)
        )
    return dict(
        SOURCE=command[12], TARGET=command[7], CONFIG_DIR=command[9], LD_DIR=command[11]
    )


def _esp_idf_linker_recipes(build, paths, edges):
    # Generator recipes follow emitted commands, independent of image role.
    linker = {}
    generated_scripts = {}
    for edge in edges:
        args = esp_idf_split_command(edge["variables"].get("COMMAND", ""))
        values = _esp_idf_linker_preprocessor_arguments(args, build)
        if values is None:
            continue
        source = Path(values["SOURCE"])
        output = Path(values["TARGET"])
        if not output.is_absolute():
            output = build / output
        logical = paths.normalize(str(output))
        if not logical.startswith("$GEN/"):
            raise ValueError(
                "Linker generator output outside build tree: " + str(output)
            )
        includes = (
            esp_idf_split_command(values["CFLAGS"])
            if "CFLAGS" in values
            else ["-I" + values["CONFIG_DIR"], "-I" + values["LD_DIR"]]
        )
        includes = [x.replace("\\", "/") for x in includes]
        expected_config = "-I" + (build / "config").as_posix()
        if (
            not includes
            or includes[0] != expected_config
            or any(not x.startswith("-I") for x in includes)
        ):
            raise ValueError("Unsupported linker preprocessor flags: " + repr(includes))
        if logical in linker:
            raise ValueError("Duplicate linker producer: " + logical)
        linker[logical] = dict(
            type="preprocess",
            source=paths.normalize(str(source)),
            includes=[paths.normalize(x[2:]) for x in includes[1:]],
            output=logical.removeprefix("$GEN/"),
        )
    ldgen = esp_idf_command_arguments(edges, "ldgen.py", required=False)
    if ldgen:
        output = Path(esp_idf_option(ldgen, "--output"))
        if not output.is_absolute():
            output = build / output
        logical = paths.normalize(str(output))
        if not logical.startswith("$GEN/") or logical in linker:
            raise ValueError("Invalid ldgen output: " + str(output))
        template = paths.normalize(esp_idf_option(ldgen, "--input"))
        if template.startswith("$GEN/") and template not in linker:
            raise ValueError("No native producer for ldgen template: " + template)
        linker[logical] = dict(
            type="ldgen", source=template, output=logical.removeprefix("$GEN/")
        )
    pending, checked = set(linker), set()
    while pending:
        ready = [
            logical
            for logical in pending
            if not linker[logical]["source"].startswith("$GEN/")
            or linker[logical]["source"] in checked
        ]
        if not ready:
            raise ValueError(
                "Cyclic or missing native linker producers: " + repr(sorted(pending))
            )
        for logical in ready:
            pending.remove(logical)
            checked.add(logical)
    for logical in linker:
        name = Path(logical).name
        if name in generated_scripts:
            raise ValueError("Ambiguous linker script basename: " + name)
        generated_scripts[name] = logical
    return linker, generated_scripts, ldgen


class EspIdfCmakeSnapshot:
    """One completed File API/Ninja snapshot, shared by all projections."""

    def __init__(self, build):
        reply = build / ".cmake/api/v1/reply"
        indices = sorted(reply.glob("index-*.json"))
        if not indices:
            raise ValueError("CMake did not produce a File API reply")
        index = json.loads(indices[-1].read_text())
        model_ref = index["reply"]["codemodel-v2"]
        if model_ref["version"]["major"] != 2:
            raise ValueError("Unsupported CMake codemodel")
        model = json.loads((reply / model_ref["jsonFile"]).read_text())
        if len(model["configurations"]) != 1:
            raise ValueError("Multi-configuration codemodel is unsupported")
        targets = {
            t.get("id", t["name"]): json.loads((reply / t["jsonFile"]).read_text())
            for t in model["configurations"][0]["targets"]
        }
        edges = esp_idf_ninja_edges(build / "build.ninja")
        self.model, self.targets, self.edges = model, targets, edges


class EspIdfCmakeProjection:
    """Project one completed snapshot without re-reading File API or Ninja data."""

    def __init__(self, build, paths, snapshot, cmake_target):
        self.build, self.paths = build, paths
        self.snapshot = snapshot or EspIdfCmakeSnapshot(build)
        self.model, self.targets, self.edges = (
            self.snapshot.model,
            list(self.snapshot.targets.values()),
            self.snapshot.edges,
        )
        self.source_root = Path(self.model["paths"]["source"])
        self.cmake_target = cmake_target

    def compiler_edges(self):
        self.objects = {}
        for edge in self.edges:
            if "_COMPILER__" in edge["rule"]:
                if len(edge["inputs"]) != 1 or len(edge["outputs"]) != 1:
                    raise ValueError("Unsupported compiler edge")
                source = Path(edge["inputs"][0])
                if not source.is_absolute():
                    source = self.source_root / source
                self.objects[edge["outputs"][0]] = self.paths.normalize(str(source))
        self.archive_edges = {
            edge["outputs"][0]: edge
            for edge in self.edges
            if "_STATIC_LIBRARY_LINKER__" in edge["rule"]
        }

    def component(self, target):
        key = target["artifacts"][0]["path"]
        groups = []
        for i, group in enumerate(target.get("compileGroups", [])):
            if group["language"] not in ("C", "CXX", "ASM") or group.get("sysroot"):
                raise ValueError("Unsupported compile language/sysroot in " + key)
            if any(include.get("isSystem") for include in group.get("includes", [])):
                raise ValueError(
                    "System include context requires a native adapter: " + key
                )
            srcs = []
            for source in target["sources"]:
                if source.get("compileGroupIndex") != i:
                    continue
                path = Path(source["path"])
                srcs.append(
                    self.paths.normalize(
                        str(path if path.is_absolute() else self.source_root / path)
                    )
                )
            options = ESP_IDF_COMPILE_PREFIX + [
                arg
                for frag in group.get("compileCommandFragments", [])
                for arg in self.paths.words(frag["fragment"])
            ]
            # Native actions supply their own stable source/debug prefix maps.
            options = [
                arg for arg in options if not arg.startswith("-fmacro-prefix-map=")
            ]
            defines = [
                self.paths.normalize(d["define"]) for d in group.get("defines", [])
            ]
            groups.append(
                {
                    "srcs": srcs,
                    "options": options,
                    "includes": [
                        self.paths.normalize(x["path"])
                        for x in group.get("includes", [])
                    ],
                    "defines": defines,
                }
            )
        if key not in self.archive_edges:
            raise ValueError("No archive edge for " + key)
        try:
            members = [self.objects[x] for x in self.archive_edges[key]["inputs"]]
        except KeyError as error:
            raise ValueError(
                "Unsupported archive input for " + key + ": " + str(error)
            ) from error
        own = [s for g in groups for s in g["srcs"]]
        if len(set(members)) != len(members) or not set(own).issubset(members):
            raise ValueError("Invalid archive membership: " + key)
        self.components[key] = {
            "groups": groups,
            "members": members,
            "member_names": {self.objects[path]: Path(path).name for path in self.archive_edges[key]["inputs"]},
            "object_archives": [],
        }

    def incorporated_archives(self):
        # Recover incorporated object libraries from exact, ordered member ranges.
        # The core archive may precede its drivers in CMake's target list.
        for key, component in self.components.items():
            own = {s for g in component["groups"] for s in g["srcs"]}
            pending = [s for s in component["members"] if s not in own]
            while pending:
                candidates = [
                    (k, v)
                    for k, v in self.components.items()
                    if k != key
                    and v["members"]
                    and pending[: len(v["members"])] == v["members"]
                    and not any(s in own for s in v["members"])
                ]
                if len(candidates) != 1:
                    raise ValueError(
                        "Cannot uniquely resolve incorporated objects in " + key
                    )
                child, data = candidates[0]
                component["object_archives"].append(child)
                pending = pending[len(data["members"]) :]

    def select_executable(self):
        executables = [
            t
            for t in self.targets
            if t["type"] == "EXECUTABLE"
            and (not self.cmake_target or t["name"] == self.cmake_target)
        ]
        if len(executables) != 1:
            raise ValueError("Expected one selected executable per project")
        self.linker, self.generated_scripts, self.ldgen = _esp_idf_linker_recipes(
            self.build, self.paths, self.edges
        )
        # Resolve -T paths against CMake's original search directories before dropping -L.
        self.executable = executables[0]

    def fragment_owner(self, fragment):
        graph = self.executable.get("backtraceGraph", {})
        node = fragment.get("backtrace")
        while node is not None:
            entry = graph["nodes"][node]
            path = graph["files"][entry["file"]]
            origin = Path(path) if Path(path).is_absolute() else self.source_root / path
            if origin.parent == self.source_root:
                return ""  # Top-level project options are not component-local.
            normalized = self.paths.normalize(str(origin))
            owner = esp_idf_sdk_owner(normalized, self.paths.owners)
            if owner:
                return owner
            node = entry.get("parent")
        return ""

    def link_fragments(self):
        self.raw_link, self.owners = [], []
        for fragment in self.executable["link"]["commandFragments"]:
            esp_idf_words = esp_idf_response_arguments(fragment["fragment"])
            self.raw_link += esp_idf_words
            self.owners += [self.fragment_owner(fragment)] * len(esp_idf_words)
        self.dirs = []
        for index, argument in enumerate(self.raw_link):
            if argument == "-L":
                if index + 1 == len(self.raw_link):
                    raise ValueError("Missing linker search directory")
                directory = Path(self.raw_link[index + 1])
            elif argument.startswith("-L"):
                directory = Path(argument[2:])
            else:
                continue
            self.dirs.append(
                directory if directory.is_absolute() else self.build / directory
            )

    def read_link(self):
        self.link, self.link_owners = [], []
        cursor = 0
        while cursor < len(self.raw_link):
            arg = self.raw_link[cursor]
            owner = self.owners[cursor]
            cursor += 1
            if arg == "-L":
                cursor += 1
                continue
            if arg.startswith(("-L", "-Wl,--Map=")):
                continue
            if arg.startswith("-l") and len(arg) > 2:
                filename = arg[3:] if arg.startswith("-l:") else "lib" + arg[2:] + ".a"
                # Classic CMake emits SDK blobs as -l names. Resolve with the exact
                # upstream search order before dropping scratch-specific -L options.
                matches = [
                    directory / filename
                    for directory in self.dirs
                    if (directory / filename).is_file()
                ]
                if matches:
                    arg = str(matches[0])
            if arg == "-T":
                script = self.raw_link[cursor]
                cursor += 1
                name = Path(script).name
                logical = (
                    self.paths.normalize(script)
                    if Path(script).is_absolute()
                    else self.paths.normalize(str(self.build / script))
                )
                generated = (
                    logical
                    if logical in self.linker
                    else self.generated_scripts.get(name)
                    if script == name
                    else None
                )
                if generated:
                    resolved = generated
                else:
                    matches = list(
                        dict.fromkeys(
                            str(p / script) for p in self.dirs if (p / script).is_file()
                        )
                    )
                    if Path(script).is_absolute() and Path(script).is_file():
                        matches = [script]
                    if len(matches) != 1:
                        raise ValueError(
                            "Unresolved or ambiguous linker script: " + script
                        )
                    resolved = self.paths.normalize(matches[0])
                    if resolved.startswith("$GEN/"):
                        raise ValueError(
                            "No native producer for linker script: " + script
                        )
                self.link += ["-T", resolved]
                self.link_owners += [owner, owner]
            else:
                self.link.append(self.paths.normalize(arg))
                self.link_owners.append(owner)

    def build_profile(self):
        self.profile = {
            "executable": self.executable["name"],
            "components": self.components,
            "link": self.link,
            "link_owners": self.link_owners,
            "linker": self.linker,
            "fragments": [],
            "ldgen_libraries": [],
        }
        if self.ldgen:
            self.profile["fragments"] = [
                self.paths.normalize(s)
                for s in esp_idf_option(self.ldgen, "--fragments-list").split(";")
                if s
            ]
            self.profile["ldgen_libraries"] = [
                self.paths.normalize(s).removeprefix("$GEN/")
                for s in Path(esp_idf_option(self.ldgen, "--libraries-file"))
                .read_text()
                .splitlines()
            ]
        environment = json.loads((self.build / "config.env").read_text())
        legacy_config = Path(environment["IDF_PATH"]) / "tools/kconfig_new/confgen.py"
        if (
            legacy_config.is_file()
            and "import gen_kconfig_doc" in legacy_config.read_text()
        ):
            # This SDK ships the generator itself, rather than the newer wrapper
            # around the separately installed kconfgen module. Preserve its code.
            self.profile["kconfig_script"] = self.paths.normalize(str(legacy_config))
            self.profile["kconfig_sources"] = [
                self.paths.normalize(str(path))
                for path in sorted(legacy_config.parent.glob("*.py"))
            ]
        self.profile["environment"] = {
            k: self.paths.normalize(v)
            for k, v in environment.items()
            if not k.endswith("_SOURCE_FILE")
        }
        self.profile["config_values"] = json.loads(
            (self.build / "config/sdkconfig.json").read_text()
        )
        self.profile["config_sha256"] = esp_idf_digest(self.profile["config_values"])

    def validate_producers(self):
        if __package__:
            from .producers import esp_idf_native_producers
        else:
            from producers import esp_idf_native_producers
        esp_idf_native_producers(self.build, self.paths, self.snapshot, self.profile)

    def extract(self):
        self.compiler_edges()
        self.components = {}
        for target in self.targets:
            if target["type"] == "STATIC_LIBRARY":
                self.component(target)
        self.incorporated_archives()
        self.select_executable()
        self.link_fragments()
        self.read_link()
        self.build_profile()
        self.validate_producers()
        return self.profile


def esp_idf_extract(build, paths, snapshot=None, cmake_target=""):
    return EspIdfCmakeProjection(build, paths, snapshot, cmake_target).extract()


def _esp_idf_link_option_words(option):
    if option.startswith("LINKER:"):
        value = option.removeprefix("LINKER:")
        words = (
            esp_idf_response_arguments(value.removeprefix("SHELL:"), depth=1)
            if value.startswith("SHELL:")
            else value.split(",")
        )
        # SDK native toolchains use GCC's linker-wrapper vocabulary.
        return ["-Wl," + ",".join(words)]
    if option.startswith("SHELL:"):
        return esp_idf_response_arguments(option.removeprefix("SHELL:"), depth=1)
    return [option] if option else []


def _esp_idf_link_option_tokens(words, paths):
    normalized = []
    cursor = 0
    while cursor < len(words):
        word = words[cursor]
        cursor += 1
        if word == "-L":
            cursor += 1
            continue
        if word.startswith(("-L", "-Wl,--Map=")):
            continue
        if word.startswith("LINKER:"):
            word = "-Wl," + word.removeprefix("LINKER:")
        normalized.append(paths.normalize(word))
    return tuple(normalized)


def esp_idf_link_option_owners(build, profile, paths):
    """Recover origin for File API flags lacking backtraces; keep option groups."""
    groups, global_groups = {}, []
    common = set(profile["common_closure"])
    for record in sorted((build / "sdk-link-options").glob("*.txt")):
        directory, *options = record.read_text().splitlines()
        owner = (
            ""
            if record.name.startswith("global")
            else esp_idf_sdk_owner(paths.normalize(directory), paths.owners)
        )
        scoped = owner in profile["sdk_components"] and owner not in common
        global_words = []
        for option in options:
            if scoped and option in ("-u", "-T", "-Xlinker", "-L"):
                raise ValueError(
                    "Component link options with arguments require SHELL: grouping: "
                    + option
                )
            words = _esp_idf_link_option_words(option)
            if scoped:
                words = _esp_idf_link_option_tokens(words, paths)
                if words:
                    groups.setdefault(words, set()).add(owner)
            else:
                global_words.extend(words)
        if global_words:
            global_groups.append(_esp_idf_link_option_tokens(global_words, paths))
    attributed = {}
    covered = set()
    for words, owners in sorted(
        groups.items(), key=lambda item: (-len(item[0]), item[0])
    ):
        # A global/common occurrence must survive regardless of optional roots.
        required = any(
            any(
                tuple(group[i : i + len(words)]) == words
                for i in range(len(group) - len(words) + 1)
            )
            for group in global_groups
        )
        for index in range(len(profile["link"]) - len(words) + 1):
            if tuple(profile["link"][index : index + len(words)]) != words:
                continue
            positions = set(range(index, index + len(words)))
            if positions & covered:
                if not positions <= covered:
                    raise ValueError(
                        "Overlapping component link option groups: " + repr(words)
                    )
                continue
            covered.update(positions)
            if required:
                continue
            for position in positions:
                if not profile["link_owners"][position]:
                    attributed.setdefault(position, set()).update(owners)
    for position, owners in attributed.items():
        values = sorted(owners)
        profile["link_owners"][position] = values[0] if len(values) == 1 else values


def esp_idf_harness(
    source, roots, components, kconfig_roots, cmake_inputs, backend=None, imported=False, kconfig_root_roles=None, tee=False
):
    """Materialize declared metadata probes in a scratch-owned CMake project."""
    return EspIdfCmakeHarness(source, components, kconfig_roots, cmake_inputs, backend, kconfig_root_roles, tee=tee).write(
        imported
    )


def esp_idf_target_link_requirements(target, component_names):
    """Keep explicit target links, excluding upstream optional-requires calls."""
    graph = target.get("backtraceGraph", {})
    result = []
    for dependency in target.get("dependencies", []):
        name = component_names.get(dependency["id"])
        if not name:
            continue
        cursor, commands = dependency.get("backtrace"), []
        while cursor is not None:
            node = graph["nodes"][cursor]
            if "command" in node:
                commands.append(graph["commands"][node["command"]])
            cursor = node.get("parent")
        if "target_link_libraries" in commands and not set(commands).intersection(
            (
                "idf_component_optional_requires",
                "__idf_component_process_optional_requires",
            )
        ):
            result.append(name)
    return list(dict.fromkeys(result))


class EspIdfCatalogProjection:
    """Keep availability, strong links and public compile contexts distinct."""

    def __init__(
        self,
        build,
        profile,
        paths,
        backend,
        synthetic,
        default_components,
        snapshot,
        description,
    ):
        self.build, self.profile, self.paths = build, profile, paths
        self.backend, self.synthetic = backend, synthetic
        self.default_components, self.snapshot, self.description = (
            default_components,
            snapshot,
            description,
        )

    def read_nodes(self):
        if self.description is None:
            self.description = json.loads(
                (self.build / "project_description.json").read_text()
            )
            if hasattr(self.backend, "description"):
                self.description = self.backend.description(
                    self.build, self.description
                )
        self.strong = (self.backend or EspIdfCmakeV2()).requirements(
            self.build, self.description
        )
        self.nodes = {}
        for name, info in self.description["build_component_info"].items():
            directory = self.paths.normalize(info["dir"])
            if not esp_idf_sdk_owner(directory, self.paths.owners) or not info["type"]:
                continue
            archive = (
                self.paths.normalize(info["file"]).removeprefix("$GEN/")
                if info["file"]
                else None
            )
            if not self.synthetic and name not in self.strong:
                # Project descriptions may list discovered components that this
                # project's restricted catalog never included or gave a target.
                if archive in self.profile["components"]:
                    raise ValueError("Missing included component requirements: " + name)
                continue
            self.nodes[name] = dict(
                self.strong[name],
                archive=archive,
                root=directory,
                includes=[
                    self.paths.normalize(str(Path(info["dir"]) / value))
                    for value in info["include_dirs"]
                ],
            )
        # SDK config-only components expose an interface, not a private link closure.
        # Upstream may retain inactive PRIV_REQUIRES in its descriptive properties.
        for name, node in self.nodes.items():
            if self.description["build_component_info"][name]["type"] == "CONFIG_ONLY":
                node["private"] = []
            missing = set(node["public"] + node["private"]) - self.nodes.keys()
            if missing:
                raise ValueError(
                    f"SDK component {name} requires unavailable components: {sorted(missing)}"
                )

    def base(self):
        self.removed = (
            {
                "esp-idf/main/libmain.a",
                "esp-idf/bazel_application_base/libbazel_application_base.a",
            }
            if self.synthetic
            else set()
        )
        self.base_component = (
            self.profile["components"].get(
                "esp-idf/bazel_application_base/libbazel_application_base.a",
                {"groups": []},
            )
            if self.synthetic
            else {"groups": []}
        )
        for key in self.removed:
            self.profile["components"].pop(key)
        self.base_context = {}
        for group in self.base_component["groups"]:
            language = (
                "CXX" if any(path.endswith(".cpp") for path in group["srcs"]) else "ASM" if any(path.endswith(".S") for path in group["srcs"]) else "C"
            )
            self.base_context[language] = {
                key: value for key, value in group.items() if key != "srcs"
            }

    def links(self):
        self.snapshot = self.snapshot or EspIdfCmakeSnapshot(self.build)
        self.model, self.targets = self.snapshot.model, self.snapshot.targets
        self.archive_names = {
            node["archive"]: name
            for name, node in self.nodes.items()
            if node["archive"]
        }
        self.component_names = {}
        for identity, target in self.targets.items():
            for artifact in target.get("artifacts", []):
                archive = self.paths.normalize(
                    str(self.build / artifact["path"])
                ).removeprefix("$GEN/")
                if archive in self.archive_names:
                    self.component_names[identity] = self.archive_names[archive]
        for identity, name in self.component_names.items():
            # REQUIRES scopes and actual public compile contexts remain distinct
            # from extra strong link edges added directly by component CMake code.
            self.nodes[name]["link"] = esp_idf_target_link_requirements(
                self.targets[identity], self.component_names
            )
        for name, node in self.nodes.items():
            record = self.build / "sdk-strong-links" / (name + ".txt")
            if record.is_file():
                dependencies = record.read_text().splitlines()
                if set(dependencies) - self.nodes.keys():
                    raise ValueError(
                        "Strong target link requires an unavailable SDK component: "
                        + name
                    )
                node["link"] = list(dict.fromkeys(node.get("link", []) + dependencies))

    def read_contexts(self):
        self.contexts = {}
        for reference in self.model["configurations"][0]["targets"]:
            if (
                not reference["name"].startswith("bazel_public_")
                and reference["name"] != "bazel_context_base"
            ):
                continue
            target = self.targets[reference.get("id", reference["name"])]
            values = {}
            for group in target["compileGroups"]:
                language = group["language"]
                values[language] = {
                    "options": ESP_IDF_COMPILE_PREFIX
                    + [
                        arg
                        for fragment in group.get("compileCommandFragments", [])
                        for arg in self.paths.words(fragment["fragment"])
                    ],
                    "defines": [
                        self.paths.normalize(value["define"])
                        for value in group.get("defines", [])
                    ],
                    "includes": [
                        self.paths.normalize(value["path"])
                        for value in group.get("includes", [])
                    ],
                }
            if reference["name"] == "bazel_context_base":
                self.base_context = values
            else:
                self.contexts[reference["name"][len("bazel_public_") :]] = values

    def project(self):
        self.profile["application_settings"] = self.base_context
        for name, node in self.nodes.items():
            node["public_context"] = self.contexts[name]
            for language, context in node["public_context"].items():
                base = self.profile["application_settings"][language]
                context["options"] = [
                    value
                    for value in context["options"]
                    if value not in base["options"]
                ]
        for data in self.profile["components"].values():
            for group in data["groups"]:
                for field in ("options", "defines"):
                    group[field] = [
                        value.replace(
                            'PROJECT_NAME="bazel_sdk_catalog"',
                            'PROJECT_NAME="$PROJECT_NAME"',
                        ).replace(
                            'PROJECT_VER="bazel-sdk-version"',
                            'PROJECT_VER="$PROJECT_VERSION"',
                        )
                        for value in group[field]
                    ]
        self.profile["sdk_components"] = self.nodes
        self.profile["common_components"] = self.description["common_component_reqs"]
        # SDK catalog registrations expose availability. Only native SDK roots and
        # configuration-selected managed roots belong to the default executable.
        # A registered override of the native main remains its ordinary entry.
        self.profile["default_roots"] = (
            []
            if self.synthetic
            else [
                name
                for name, node in self.nodes.items()
                if node["archive"] in self.profile["link"]
                and (
                    node["root"].startswith(("$IDF/", "$PROJECT_IMPORT/"))
                    or name == "main"
                    or name in self.default_components
                )
            ]
        )
        zipped = [
            (value, owner)
            for value, owner in zip(self.profile["link"], self.profile["link_owners"])
            if value not in self.removed
        ]
        self.profile["link"] = [value for value, _ in zipped]
        self.profile["link_owners"] = [owner for _, owner in zipped]
        self.profile["ldgen_libraries"] = [
            value
            for value in self.profile["ldgen_libraries"]
            if value not in self.removed
        ]

    def build_profile(self):
        self.read_nodes()
        self.base()
        self.links()
        self.read_contexts()
        self.project()
        return self.profile


def esp_idf_catalog_profile(
    build,
    profile,
    paths,
    backend=None,
    synthetic=True,
    default_components=(),
    snapshot=None,
    description=None,
):
    """Preserve SDK graph metadata independently of the application's target graph."""
    return EspIdfCatalogProjection(
        build,
        profile,
        paths,
        backend,
        synthetic,
        default_components,
        snapshot,
        description,
    ).build_profile()
