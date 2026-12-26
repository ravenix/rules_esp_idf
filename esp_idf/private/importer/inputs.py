"""Action input contracts from configured CMake scopes and Ninja recipes.

Directory inventories are bounded by declared source roots and CMake include
scopes. They are candidate inputs for Bazel's compiler dependency discovery,
not an assertion that CMake supplies a complete transitive header list.
"""

import json
import os
from pathlib import Path

if __package__:
    from .host_tools import esp_idf_split_command
    from .ninja import esp_idf_ninja_edges
    from .source_inputs import EspIdfFileInventory, EspIdfTextualInputs
    from .producers import esp_idf_producer_closure
else:
    from host_tools import esp_idf_split_command
    from ninja import esp_idf_ninja_edges
    from source_inputs import EspIdfFileInventory, EspIdfTextualInputs
    from producers import esp_idf_producer_closure


class EspIdfInputScopes:
    def __init__(self, paths, declared_files=None, producers=None):
        self.producers = producers or {}
        self.paths = paths
        self.roots = {token: Path(root) for root, token in paths.roots}
        self.inventory = {}
        self.files = {}
        self.compile_scopes = {}
        self.configure_links = {}
        self.textual = EspIdfTextualInputs()
        self.quoted_edges, self.quoted_closures = {}, {}
        self.declared = (
            EspIdfFileInventory(
                str(Path(os.path.abspath(path))) for path in declared_files
            )
            if declared_files is not None
            else None
        )
        self.declared_roots = {}
        if self.declared is not None:
            for root, token in paths.roots:
                directory = os.path.abspath(root)
                if token not in self.declared_roots and self.declared.scope(directory):
                    self.declared_roots[token] = Path(directory)

    def path(self, logical):
        token, _, relative = logical.partition("/")
        if token not in self.roots:
            raise ValueError("Undeclared action input root: " + logical)
        return self.roots[token] / relative

    def file(self, path):
        # Resolve .. lexically; following SDK symlinks would discard label roots.
        path = Path(os.path.abspath(path))
        if path in self.files:
            return self.files[path]
        logical = self.paths.normalize(str(path))
        if logical.startswith("$GEN/"):
            if path.is_symlink():
                # SDKs can expose pre-generated sources through configure-time
                # file links (for example mbedTLS link_to_source). Bind the
                # original declared File and publish portable copied bytes.
                target = Path(os.readlink(path))
                target = Path(
                    os.path.abspath(
                        target if target.is_absolute() else path.parent / target
                    )
                )
                origin = self.paths.normalize(str(target))
                if origin.startswith(("$GEN/", "$PROJECT/")):
                    raise ValueError(
                        "Configure-time source link must reference a declared source: "
                        + logical
                    )
                token, _, relative = origin.partition("/")
                target = self.declared_roots.get(token, self.roots[token]) / relative
                if self.declared is not None and str(target) not in self.declared.files:
                    raise ValueError(
                        "Configure-time source link is not declared: " + origin
                    )
                self.file(target)
                self.configure_links[logical] = origin
                self.files[path] = [logical]
                return self.files[path]
            if logical in self.producers:
                return [logical]
            if logical in getattr(self.paths, "configure_files", {}):
                self.files[path] = [logical]
                return [logical]
            if logical != "$GEN/config/sdkconfig.h":
                raise ValueError(
                    "No native producer for configure-time input: " + logical
                )
            return []  # Supplied by EspIdfConfigInfo, never exported as a source.
        if logical.startswith("$PROJECT/"):
            return []  # Synthetic CMake probes are not image input artifacts.
        if self.declared is not None:
            token, _, relative = logical.partition("/")
            candidates = [str(Path(os.path.abspath(Path(root) / relative))) for root, owner in self.paths.roots if owner == token]
            if not any(candidate in self.declared.files for candidate in candidates):
                raise ValueError("Native input is outside the declared File inventory: " + logical)
        if not path.is_file():
            raise ValueError("Missing declared action input: " + str(path))
        self.files[path] = [logical]
        return self.files[path]

    def directory(self, logical, required=True):
        if logical.startswith("$PROJECT/"):
            return []  # Synthetic probes are never image input artifacts.
        if logical not in self.inventory:
            directory = self.path(logical)
            if not directory.exists() and not required:
                return sorted(value for value in self.producers if value.startswith(logical + "/"))  # CMake and compilers permit absent include directories.
            if not directory.is_dir():
                raise ValueError("Missing CMake include/tool scope: " + logical)
            files = []
            if self.declared is not None and not logical.startswith("$GEN/"):
                token, _, relative = logical.partition("/")
                # Scratch aliases can be shorter than original roots. Inventory
                # membership belongs to declared Files, not the alias spelling.
                declared_directory = Path(
                    os.path.abspath(
                        self.declared_roots.get(token, self.roots[token]) / relative
                    )
                )
                for filename in self.declared.scope(str(declared_directory)):
                    relative = Path(filename).relative_to(declared_directory)
                    if any(
                        part in (".git", "__pycache__", "CMakeFiles")
                        for part in relative.parts[:-1]
                    ):
                        continue
                    if relative.name in (
                        ".git",
                        "BUILD",
                        "BUILD.bazel",
                        "MODULE.bazel",
                        "MODULE.bazel.lock",
                        "REPO.bazel",
                        "WORKSPACE",
                        "WORKSPACE.bazel",
                    ):
                        continue
                    files.extend(self.file(Path(filename)))
            else:
                for root, dirs, names in os.walk(directory, followlinks=True):
                    dirs[:] = sorted(
                        name
                        for name in dirs
                        if name not in (".git", "__pycache__", "CMakeFiles")
                    )
                    ancestors = {
                        ancestor.resolve()
                        for ancestor in [Path(root), *Path(root).parents]
                        if ancestor == directory or ancestor.is_relative_to(directory)
                    }
                    for name in dirs:
                        child = (Path(root) / name).resolve()
                        if child in ancestors:
                            raise ValueError(
                                "Cyclic CMake input scope: " + str(Path(root) / name)
                            )
                    for name in sorted(names):
                        if name in (
                            ".git",
                            "BUILD",
                            "BUILD.bazel",
                            "MODULE.bazel",
                            "MODULE.bazel.lock",
                            "REPO.bazel",
                            "WORKSPACE",
                            "WORKSPACE.bazel",
                        ):
                            continue
                        if logical == "$GEN/config" and name in (
                            "sdkconfig.cmake",
                            "sdkconfig.json",
                            "kconfig_menus.json",
                        ):
                            continue  # Configure metadata; sdkconfig.h has a native producer.
                        if logical.startswith("$GEN/") and name in (
                            "cmake_install.cmake",
                            "CTestTestfile.cmake",
                            "Makefile",
                            "build.ninja",
                        ):
                            continue  # CMake's own build-system metadata is not image.
                        files.extend(self.file(Path(root) / name))
            if logical.startswith("$GEN/"):
                files += [value for value in self.producers if value.startswith(logical + "/")]
            self.inventory[logical] = sorted(set(files))
        return self.inventory[logical]

    def compile(self, includes, sources=()):
        source_directories = sorted(
            {
                source.rsplit("/", 1)[0]
                for source in sources
                if not source.startswith(("$GEN/", "$PROJECT/"))
            }
        )
        key = (tuple(includes), tuple(source_directories))
        if key in self.compile_scopes:
            return self.compile_scopes[key]
        files = set()
        for directory in includes:
            files.update(self.directory(directory, required=False))
        for directory in source_directories:
            # The source directory is the compiler's implicit quoted-include
            # search scope, including macro-computed textual inclusions.
            files.update(self.directory(directory))
        # Quoted textual includes may escape include directories (../api/foo.c).
        # Follow literal edges in every candidate, retaining conditional branches.
        # Cache quoted closures independently of each overlapping CMake scope.
        initial = tuple(files)
        for logical in initial:
            files.update(self.quoted_closure(logical))
        self.compile_scopes[key] = sorted(files)
        return self.compile_scopes[key]

    def quoted_closure(self, logical):
        if logical not in self.quoted_closures:
            found, pending = set(), [logical]
            while pending:
                current = pending.pop()
                if current in found:
                    continue
                found.add(current)
                if current in self.producers:
                    # Generated bytes become readable only after the projected
                    # producer runs. Compile planning indexes them at that boundary.
                    continue
                if current in self.quoted_closures:
                    found.update(self.quoted_closures[current])
                    continue
                if current not in self.quoted_edges:
                    path = Path(os.path.abspath(self.path(current)))
                    edges = []
                    for name in self.textual.quoted(str(path)):
                        relative = path.parent / name
                        if relative.is_file():
                            edges.extend(self.file(relative))
                    self.quoted_edges[current] = tuple(edges)
                pending.extend(self.quoted_edges[current])
            self.quoted_closures[logical] = frozenset(found)
        return self.quoted_closures[logical]

    def textual_snapshot(self):
        # Wire fields: quoted, literal, dynamic, linker references, LTO state.
        return {
            self.paths.normalize(path): [record[0], *self.textual.directives(path), record[3], record[4]]
            for path, record in self.textual.records.items()
        }

    def command(self, edges, script, dynamic_inputs=()):
        found = []
        for edge in edges:
            words = esp_idf_split_command(edge["variables"].get("COMMAND", ""))
            matches = [
                word for word in words if word.replace("\\", "/").endswith("/" + script)
            ]
            if not matches:
                continue
            if len(matches) != 1:
                raise ValueError("Ambiguous generator script: " + script)
            start = words.index(matches[0])
            args = words[start:]
            if "&&" in args:
                args = args[: args.index("&&")]
            # ldgen's objdump comes from the worker-selected compiler toolchain;
            # its complete distribution is already a native tool input.
            tools = {
                args[index + 1]
                for index, value in enumerate(args[:-1])
                if script == "ldgen.py" and value == "--objdump"
            }
            files = set()
            for word in [
                item
                for value in args + edge["inputs"] + edge.get("implicit", [])
                for item in value.split(";")
            ]:
                if word in tools:
                    continue
                path = Path(word)
                if path.is_absolute() and path.exists():
                    logical = self.paths.normalize(str(path))
                    if logical.startswith("$GEN/"):
                        continue  # Generated config/template inputs have native producers.
                    files.update(
                        self.directory(logical) if path.is_dir() else self.file(path)
                    )
            # Python's imports belong to the script's explicitly selected package.
            script_path = Path(matches[0])
            files.update(self.directory(self.paths.normalize(str(script_path.parent))))
            found.append(
                dict(
                    script=self.paths.normalize(str(script_path)),
                    inputs=sorted(files - set(dynamic_inputs)),
                )
            )
        if found and any(item != found[0] for item in found):
            raise ValueError("Inconsistent generator input contracts: " + script)
        return found[0] if found else None


def esp_idf_kconfig_inputs(build, scopes):
    # Use the SDK-selected parser, including its source/rsource/osource semantics,
    # rather than approximating the Kconfig language with filename patterns.
    try:
        from esp_kconfiglib import core as kconfiglib

        options = dict(print_report=False)
    except ImportError:
        import kconfiglib

        options = {}
    environment = json.loads((build / "config.env").read_text())
    previous = dict(os.environ)
    try:
        os.environ.update(environment)
        if options:
            options["parser_version"] = int(
                os.environ.get("KCONFIG_PARSER_VERSION", "1")
            )
        config = kconfiglib.Kconfig(
            str(scopes.roots["$IDF"] / "Kconfig"), warn=False, **options
        )
        files = set()
        for filename in config.kconfig_filenames:
            path = Path(filename)
            if not path.is_absolute():
                path = Path(os.environ.get("srctree", ".")) / path
            path = Path(os.path.abspath(path))
            if path.is_relative_to(build):
                continue  # Native configuration action recreates source-list files.
            files.update(scopes.file(path))
        files.update(scopes.file(scopes.roots["$IDF"] / "sdkconfig.rename"))
        for key, value in environment.items():
            if "RENAME" in key:
                for filename in value.split(";"):
                    if filename and Path(filename).is_file():
                        files.update(scopes.file(Path(filename)))
        return sorted(files)
    finally:
        os.environ.clear()
        os.environ.update(previous)


def esp_idf_action_inputs(build, profile, paths, snapshot=None, declared_files=None):
    compile_producers = esp_idf_producer_closure(profile.get("native_producers", {}), profile.get("producer_roots", {}).get("compile", []))
    scopes = EspIdfInputScopes(paths, declared_files, compile_producers)
    for component in profile["components"].values():
        for group in component["groups"]:
            group["inputs"] = scopes.compile(group["includes"], group["srcs"])
    for node in profile["sdk_components"].values():
        node["headers"] = scopes.compile(
            sorted(
                {
                    directory
                    for context in node["public_context"].values()
                    for directory in context["includes"]
                }
            )
        )
    profile["application_inputs"] = scopes.compile(
        sorted(
            {
                directory
                for context in profile["application_settings"].values()
                for directory in context["includes"]
            }
        )
    )
    for recipe in profile["linker"].values():
        recipe["inputs"] = scopes.compile(
            recipe.get("includes", []), [recipe["source"]]
        )
        if not recipe["source"].startswith("$GEN/"):
            recipe["inputs"] = sorted(
                set(recipe["inputs"] + scopes.file(scopes.path(recipe["source"])))
            )
    edges = (
        snapshot.edges
        if snapshot is not None
        else esp_idf_ninja_edges(build / "build.ninja")
    )
    profile["ldgen"] = scopes.command(
        edges, "ldgen.py", profile["fragments"] + profile["ldgen_libraries"]
    )
    for recipe in profile.get("native_producers", {}).values():
        files = set(recipe["inputs"])
        for command in recipe["commands"]:
            for word in command["argv"][1:]:
                for value in word.split(";"):
                    value = value.split("=", 1)[-1] if value.startswith("-D") else value
                    if not value.startswith("$") or value.startswith("$GEN/") or value in ("$PROJECT_NAME", "$PROJECT_VERSION", "$PYTHON", "$CMAKE"):
                        continue
                    path = scopes.path(value)
                    if path.is_file():
                        files.update(scopes.file(path))
                        if path.suffix in (".py", ".cmake"):
                            package = value.rsplit("/", 1)[0]
                            if value.startswith(("$IDF/tools/cmake/", "$IDF/tools/cmakev2/")):
                                package = "/".join(value.split("/")[:3])
                            files.update(scopes.directory(package))
                    elif path.is_dir():
                        files.update(scopes.directory(value))
        recipe["inputs"] = sorted(files)
    profile["kconfig_inputs"] = esp_idf_kconfig_inputs(build, scopes)
    profile["link_inputs"] = {}
    for index, value in enumerate(profile["link"]):
        if (
            value.startswith("$")
            and not value.startswith("$GEN/")
            and scopes.path(value).is_file()
        ):
            profile["link_inputs"][value] = (
                scopes.compile([], [value]) + [value]
                if index and profile["link"][index - 1] == "-T"
                else [value]
            )

    if scopes.configure_links:
        profile["configure_links"] = scopes.configure_links

    return scopes
