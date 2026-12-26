"""Build-system lifecycle adapters; native actions consume one shared model.

CMake's codemodel-v2 is independent of the ESP-IDF build-system version.
"""

import json
import sys
from pathlib import Path


class EspIdfCmakeV2:
    name = "v2"

    def reconfigure(self, build):
        return _esp_idf_manifest_reconfigure(build)

    def requirements(self, build, description):
        requirements = {}
        for line in (build / "sdk-deps.txt").read_text().splitlines():
            name, public, private = line.split("|")
            requirements[name] = {
                "public": [value for value in public.split(";") if value],
                "private": [value for value in private.split(";") if value],
            }
        return requirements

    def profile(self, profile):
        pass


class EspIdfCmakeV1:
    name = "v1"

    def reconfigure(self, build):
        return _esp_idf_manifest_reconfigure(build)

    def requirements(self, build, description):
        return {
            name: {
                "public": list(dict.fromkeys(info["reqs"] + info["managed_reqs"])),
                "private": list(
                    dict.fromkeys(info["priv_reqs"] + info["managed_priv_reqs"])
                ),
            }
            for name, info in description["build_component_info"].items()
        }

    def description(self, build, description):
        if "build_component_info" in description:
            return description
        exported = json.loads((build / "sdk-component-properties.json").read_text())
        fields = {
            "reqs": "REQUIRES",
            "priv_reqs": "PRIV_REQUIRES",
            "managed_reqs": "MANAGED_REQUIRES",
            "managed_priv_reqs": "MANAGED_PRIV_REQUIRES",
            "include_dirs": "INCLUDE_DIRS",
        }
        components = {}
        for name, info in exported["components"].items():
            # Older make_json_list serializes an empty CMake list as [""].
            # Empty entries do not name a requirement or an include directory.
            components[name] = {
                key: [item for item in info[value] if item]
                for key, value in fields.items()
            }
            components[name].update(
                dir=info["COMPONENT_DIR"][0],
                type=info["COMPONENT_TYPE"][0] if info["COMPONENT_TYPE"] else "",
                file=info["FILE"][0] if info["FILE"] else "",
            )
        return dict(
            description,
            build_component_info=components,
            common_component_reqs=[item for item in exported["common"] if item],
        )

    def profile(self, profile):
        profile["environment"]["IDF_BUILD_V2"] = ""


def _esp_idf_artifact_metadata_command(build, edge, words, elf, binary, directory=None):
    """Recognize SDK working-directory, diagnostic and declared stamp helpers."""

    def esp_idf_path(value):
        path = Path(value)
        return (path if path.is_absolute() else (directory or build) / path).resolve()

    if not words:
        return True
    if words[0].lower() == "cd":
        arguments = words[2:] if words[1:2] in (["/D"], ["/d"]) else words[1:]
        return len(arguments) == 1 and esp_idf_path(arguments[0]).is_relative_to(build.resolve())
    if Path(words[0]).name.lower() not in ("cmake", "cmake.exe") or words[1:2] != [
        "-E"
    ]:
        return False
    if words[2:3] == ["echo"]:
        return not set(words[3:]).intersection(
            (">", ">>", "<", "|", "||", "&", ";", "2>", "2>&1")
        )
    outputs = {
        (Path(value) if Path(value).is_absolute() else build / value).resolve()
        for value in edge.get("outputs", [])
    }

    def esp_idf_stamp(value):
        path = esp_idf_path(value)
        return (
            path in outputs
            and path not in (elf, binary)
            and path.name.endswith(("_timestamp", ".stamp"))
        )

    if words[2:3] == ["md5sum"] and len(words) == 6 and words[4] == ">":
        source, output = esp_idf_path(words[3]), esp_idf_path(words[5])
        # v2 writes its known checksum sidecar without declaring a byproduct.
        return (
            source in (elf, binary)
            and output not in (elf, binary)
            and (esp_idf_stamp(words[5]) or output == Path(str(source) + ".md5sum"))
        )
    if words[2:3] in (["touch"], ["touch_nocreate"]) and len(words) > 3:
        return all(esp_idf_stamp(value) for value in words[3:])
    return False


class EspIdfArtifactRecipes:
    """Recognize selected SDK producers and reject every unmodeled side command."""

    def __init__(self, build, snapshot, cmake_target, ram_application, signing_version=None, signing_keys=(), tee_partition_table=None, manual_digest_key=None):
        self.build, self.snapshot, self.cmake_target = build, snapshot, cmake_target
        self.ram_application = ram_application
        self.tee_partition_table = Path(tee_partition_table).resolve() if tee_partition_table else None
        self.signing_version = signing_version
        self.signing_keys = {Path(path).resolve() for path in signing_keys}
        self.manual_digest_key = Path(manual_digest_key).resolve() if manual_digest_key else None
        if self.manual_digest_key and (signing_version != 1 or not self.signing_keys
                                       or not self.manual_digest_key.is_relative_to(build.resolve())):
            raise ValueError("Manual bootloader digest metadata requires a declared V1 key inside the build tree")

    def executable(self):
        executables = [
            target
            for target in self.snapshot.targets.values()
            if target["type"] == "EXECUTABLE"
            and (not self.cmake_target or target["name"] == self.cmake_target)
        ]
        if len(executables) != 1:
            raise ValueError("Expected one selected executable for artifact import")
        self.elf = (self.build / executables[0]["artifacts"][0]["path"]).resolve()

    @staticmethod
    def _segments(command):
        segments, segment = [], []
        for word in command + ["&&"]:
            if word == "&&":
                segments.append(segment)
                segment = []
            else:
                segment.append(word)
        return segments

    def _conversion(self, words, directory):
        if "elf2image" not in words:
            return None
        index = words.index("elf2image")
        tool = next(
            (
                i
                for i, word in enumerate(words[:index])
                if Path(word).name in ("esptool.py", "esptool")
                or (word == "esptool" and i and words[i - 1] == "-m")
            ),
            None,
        )
        if tool is None:
            return None
        args = words[tool + 1 :]
        output_option = "-o" if "-o" in args else "--output"
        if args.count(output_option) != 1 or len(args) < 3:
            raise ValueError("Unsupported elf2image producer")
        output_index = args.index(output_option)
        output = Path(args[output_index + 1])
        input_elf = Path(args[-1])
        if not input_elf.is_absolute():
            input_elf = directory / input_elf
        if input_elf.resolve() != self.elf:
            return None
        if not (
            tool == 0
            or (tool == 1 and Path(words[tool]).name == "esptool.py")
            or (tool == 2 and words[1:3] == ["-m", "esptool"])
        ):
            raise ValueError("Unsupported elf2image tool invocation")
        if output_index != len(args) - 3:
            raise ValueError("Unsupported elf2image input/output ordering")
        binary = output if output.is_absolute() else directory / output
        return dict(arguments=args[:output_index], binary=str(binary.resolve()))

    def read_commands(self):
        if __package__:
            from .host_tools import esp_idf_split_command
        else:
            from host_tools import esp_idf_split_command

        self.conversions, self.checks, self.commands, self.signatures = [], [], [], []
        self.derived_keys, self.bootloader_digests = {}, []
        if self.manual_digest_key:
            # Origin: the SDK-resolved manual V1 sentinel from lock_import.
            # Rationale: this profile has no native digest-private-key edge;
            # its exact derived path is bound to the declared local signer.
            # No secret is read/derived by this metadata importer.
            self.derived_keys[self.manual_digest_key] = None
        for edge in self.snapshot.edges:
            words = esp_idf_split_command(edge["variables"].get("COMMAND", ""))
            segments = self._segments(words)
            imported = dict(edge=edge, segments=segments, directories=[], known=set(), conversion=False)
            self.commands.append(imported)
            directory = self.build.resolve()
            for position, words in enumerate(segments):
                imported["directories"].append(directory)
                if words and words[0].lower() == "cd":
                    arguments = words[2:] if words[1:2] in (["/D"], ["/d"]) else words[1:]
                    if len(arguments) == 1:
                        path = Path(arguments[0])
                        directory = (path if path.is_absolute() else directory / path).resolve()
                    continue
                # Printed instructions are not executable producers.
                if "-E" in words and "echo" in words:
                    continue
                if any(
                    Path(word).name in ("espsecure.py", "espsecure") for word in words
                ) or words[1:3] == ["-m", "espsecure"]:
                    if self.signing_version not in (1, 2):
                        raise ValueError("Unsupported image signing/encryption producer: bind an explicit signing key")
                    operations = [value.replace("_", "-") for value in words if value.replace("_", "-") in (
                        "sign-data", "extract-public-key", "digest-private-key", "digest-secure-bootloader"
                    )]
                    if len(operations) != 1:
                        raise ValueError("Unsupported native security producer")
                    operation = operations[0]
                    command_index = next(i for i, value in enumerate(words) if Path(value).name in ("espsecure", "espsecure.py"))
                    if not (command_index == 0 or (command_index == 1 and Path(words[1]).name == "espsecure.py") or (command_index == 2 and words[1:3] == ["-m", "espsecure"])):
                        raise ValueError("Unsupported native security tool invocation")
                    key_option = "--keyfile" if "--keyfile" in words else "-k"
                    if words.count(key_option) != 1:
                        raise ValueError("Native security producer has no unambiguous key binding")
                    key = Path(words[words.index(key_option) + 1])
                    key = (key if key.is_absolute() else directory / key).resolve()
                    if operation != "digest-secure-bootloader" and key not in self.signing_keys:
                        raise ValueError("Native security producer uses an undeclared signing key")
                    if operation in ("digest-private-key", "digest-secure-bootloader"):
                        if self.signing_version != 1:
                            raise ValueError("Bootloader digest producers require Secure Boot V1")
                        operation_index = next(i for i, value in enumerate(words) if value.replace("_", "-") == operation)
                        options = words[operation_index + 1:-1]
                        allowed = (key_option, "--keylen") if operation == "digest-private-key" else (key_option, "-o", "--output")
                        if len(options) % 2 or any(option not in allowed for option in options[::2]) or len(set(options[::2])) != len(options) // 2:
                            raise ValueError("Unsupported V1 bootloader digest option")
                        if operation == "digest-private-key":
                            if "--keylen" not in options or int(options[options.index("--keylen") + 1]) not in (192, 256):
                                raise ValueError("Unsupported SDK bootloader key encoding")
                            output = Path(words[-1])
                            output = (output if output.is_absolute() else directory / output).resolve()
                            if not output.is_relative_to(self.build.resolve()):
                                raise ValueError("Derived hardware key escapes the selected build tree")
                            self.derived_keys[output] = key
                        else:
                            self.bootloader_digests.append(key)
                    if operation == "sign-data":
                        version_option = "--version" if "--version" in words else "-v"
                        if words.count(version_option) != 1 or int(words[words.index(version_option) + 1]) != self.signing_version:
                            raise ValueError("Native signature version and declared key differ")
                        output_option = "-o" if "-o" in words else "--output"
                        if words.count(output_option) != 1:
                            raise ValueError("Native signature requires an explicit output")
                        position_after_operation = next(i for i, value in enumerate(words) if value.replace("_", "-") == operation) + 1
                        cursor = position_after_operation
                        while cursor < len(words) - 1:
                            if words[cursor] not in (version_option, key_option, output_option) or cursor + 1 >= len(words) - 1:
                                raise ValueError("Unsupported native signature option: " + words[cursor])
                            cursor += 2
                        source = Path(words[-1])
                        output = Path(words[words.index(output_option) + 1])
                        source = (source if source.is_absolute() else directory / source).resolve()
                        output = (output if output.is_absolute() else directory / output).resolve()
                        if not source.is_relative_to(self.build.resolve()) or not output.is_relative_to(self.build.resolve()):
                            raise ValueError("Native signature escapes the selected build tree")
                        signature = dict(source=str(source), output=str(output), version=self.signing_version)
                        if signature not in self.signatures:
                            self.signatures.append(signature)
                        imported["known"].add(position)
                        imported["signature_output"] = output
                    continue
                recipe = self._conversion(words, directory)
                if recipe is not None:
                    if recipe not in self.conversions:
                        self.conversions.append(recipe)
                    imported["known"].add(position)
                    imported["conversion"] = True
                script = next(
                    (
                        i
                        for i, word in enumerate(words)
                        if Path(word).name == "check_sizes.py"
                    ),
                    None,
                )
                if script is not None and words[script + 1 :]:
                    self.checks.append((words[script + 1 :], imported, position, directory))

    def read_policies(self):
        if len(self.conversions) != 1:
            raise ValueError(
                "Expected one selected elf2image producer, found "
                + str(len(self.conversions))
            )
        self.conversion = self.conversions[0]
        if any(key not in self.derived_keys for key in self.bootloader_digests):
            raise ValueError("Bootloader digest uses an undeclared derived hardware key")
        selected_binaries = {self.conversion["binary"]} | {item["output"] for item in self.signatures if item["source"] == self.conversion["binary"]}
        self.policies = []
        for args, imported, position, directory in self.checks:
            self.binary = Path(args[-1])
            if not self.binary.is_absolute():
                self.binary = directory / self.binary
            if str(self.binary.resolve()) not in selected_binaries:
                continue
            if args[:1] != ["--offset"] or len(args) < 5:
                raise ValueError("Unsupported SDK size-check producer")
            boundary = int(args[1], 0)
            if args[2] == "bootloader" and len(args) == 5:
                offset = int(args[3], 0)
                policy = dict(
                    type="flash_region", offset=offset, limit=boundary - offset
                )
            elif args[2:7] == ["partition", "--type", "app", "--subtype", "tee_0"] and len(args) == 9:
                table = Path(args[-2])
                table = (table if table.is_absolute() else directory / table).resolve()
                if table != self.tee_partition_table:
                    raise ValueError("Native TEE size check differs from its declared partition table")
                policy = dict(type="tee_partition", subtype="tee_0")
            elif args[2:5] == ["partition", "--type", "app"] and len(args) == 7:
                policy = dict(type="app_partition")
            else:
                raise ValueError("Unsupported SDK size-check producer: " + repr(args))
            if policy not in self.policies:
                self.policies.append(policy)
            imported["known"].add(position)
        if self.ram_application:
            if self.policies:
                raise ValueError("RAM application has a flash size policy")
            self.policies.append(dict(type="ram_application"))
        if len(self.policies) != 1:
            raise ValueError(
                "Expected one selected SDK size policy, found "
                + str(len(self.policies))
            )

    def validate(self):
        self.binary = Path(self.conversion["binary"])
        for imported in self.commands:
            edge = imported["edge"]
            if not imported["conversion"] and edge.get("rule") != "phony":
                for value in edge.get("outputs", []):
                    output = Path(value)
                    if (
                        output.name == self.binary.name
                        and (
                            output if output.is_absolute() else self.build / output
                        ).resolve()
                        == self.binary
                    ):
                        raise ValueError(
                            "Unsupported competing image producer: " + value
                        )
            if imported["known"]:
                for position, words in enumerate(imported["segments"]):
                    if position not in imported[
                        "known"
                    ] and not _esp_idf_artifact_metadata_command(
                        self.build, edge, words, self.elf, imported.get("signature_output", self.binary), imported["directories"][position]
                    ):
                        raise ValueError(
                            "Unsupported image producer command: " + repr(words)
                        )

    def import_artifacts(self):
        self.executable()
        self.read_commands()
        self.read_policies()
        self.validate()
        image = dict(arguments=self.conversion["arguments"])
        selected = [item for item in self.signatures if item["source"] == self.conversion["binary"]]
        if len(selected) > 1:
            raise ValueError("Ambiguous selected native signature producer")
        if selected:
            image["signature"] = dict(version=selected[0]["version"], output=Path(selected[0]["output"]).relative_to(self.build.resolve()).as_posix())
        return image, self.policies[0]


def esp_idf_artifact_recipes(build, snapshot, cmake_target="", *, ram_application=False, signing_version=None, signing_keys=(), tee_partition_table=None, manual_digest_key=None):
    """Import selected SDK producers using the resolved SDK configuration."""
    return EspIdfArtifactRecipes(
        build, snapshot, cmake_target, ram_application, signing_version, signing_keys, tee_partition_table, manual_digest_key
    ).import_artifacts()


def _esp_idf_manifest_reconfigure(build):
    context = build / "bazel-manifest-context.json"
    resolved = build / "config/sdkconfig.json"
    if not context.exists():
        return False
    previous = json.loads(context.read_text())
    context.unlink()
    if not previous["manifests"] or not resolved.exists():
        return False
    current = json.loads(resolved.read_text())
    if previous["config"] != current:
        return True
    if previous["missing"]:
        raise ValueError(
            "Unresolved manifest Kconfig conditions: " + ", ".join(previous["missing"])
        )
    return False


def esp_idf_build_system(sdk, requested=""):
    """Validate the explicitly selected adapter without choosing an alternative."""
    if requested not in ("v1", "v2"):
        raise ValueError(
            "Explicit ESP-IDF build system v1 or v2 is required: " + requested
        )
    available = {
        "v1": (sdk / "tools/cmake/project.cmake").is_file(),
        "v2": (sdk / "tools/cmakev2/idf.cmake").is_file(),
    }
    selected = requested
    if not available[selected]:
        raise ValueError(
            "ESP-IDF build system " + selected + " is unavailable in the selected SDK"
        )
    return EspIdfCmakeV2() if selected == "v2" else EspIdfCmakeV1()


class EspIdfManifestRequirements:
    """Interpret local SDK manifests and render their complete CMake projection."""

    def __init__(self, output, components, selected=None, native=None):
        self.output = Path(output)
        self.names = tuple(components[::2])
        self.components = tuple(zip(components[::2], components[1::2]))
        self.selected = selected
        self.native = json.loads(Path(native).read_text()) if native else None

    @staticmethod
    def _properties(name, manifest, bindings):
        from idf_component_tools.build_system_tools import build_name

        properties = {}
        if name in bindings:
            for field, prop in [("public", "REQUIRES"), ("private", "PRIV_REQUIRES")]:
                values = [build_name(value) for value in bindings[name][field]]
                for key in (prop, "MANAGED_" + prop):
                    properties[key] = values
        else:
            for dependency in manifest.requirements:
                if dependency.meta or not dependency.is_required:
                    continue
                prop = "REQUIRES" if dependency.is_public else "PRIV_REQUIRES"
                for key in (prop, "MANAGED_" + prop):
                    properties.setdefault(key, []).append(build_name(dependency.name))
        return properties

    def _read(self, bindings):
        from collections import OrderedDict
        from idf_component_manager.cmake_component_requirements import ComponentName
        from idf_component_tools.manager import ManifestManager

        requirements = OrderedDict(
            (ComponentName("idf", name), dict(self.native.get(name, {})) if self.native is not None else {}) for name in self.names
        )
        versions, manifests = [], 0
        for name, directory in self.components:
            if self.selected is not None and name not in self.selected:
                continue
            if not (Path(directory) / "idf_component.yml").is_file():
                continue
            manifest = ManifestManager(directory, name).load()
            manifests += 1
            version = getattr(manifest, "version", None)
            if version is not None:
                versions.append((name, str(version)))
            destination = requirements[ComponentName("idf", name)]
            for prop, values in self._properties(name, manifest, bindings).items():
                if name in bindings:
                    destination[prop] = destination.get(prop, []) + values if self.native is not None else values
                else:
                    destination.setdefault(prop, []).extend(values)
        return versions, requirements, manifests

    def write(self):
        import os
        from idf_component_manager.cmake_component_requirements import (
            handle_project_requirements,
        )
        from idf_component_tools.debugger import KCONFIG_CONTEXT

        if __package__:
            from .rendering import EspIdfTemplates
        else:
            from rendering import EspIdfTemplates

        context = KCONFIG_CONTEXT.get()
        context.update_from_file(self.output.parent / "config/sdkconfig.json")
        input_config = dict(context.sdkconfig)
        bindings_path = os.environ.get("ESP_IDF_MANIFEST_EDGES")
        bindings = json.loads(Path(bindings_path).read_text()) if bindings_path else {}
        versions, requirements, manifests = self._read(bindings)
        # Upstream retains ownership of registry namespaces and local/SDK names.
        handle_project_requirements(requirements)
        properties = [
            (component.name, prop, value)
            for component, values in requirements.items()
            for prop, entries in values.items()
            for value in entries
        ]
        self.output.write_text(
            EspIdfTemplates().render(
                "cmake/component_requirements.cmake.j2",
                versions=versions,
                properties=properties,
                resets=[(name, prop) for name, entries in (self.native or {}).items() for prop in entries],
            )
        )
        (self.output.parent / "bazel-manifest-context.json").write_text(
            json.dumps(
                dict(
                    config=input_config,
                    manifests=manifests,
                    missing=sorted(context.missed_keys),
                ),
                sort_keys=True,
            )
        )


def esp_idf_manifest_requirements(output, components, manifest_components=None, native=None):
    """Interpret declared local manifests with upstream APIs, without resolving or fetching."""
    EspIdfManifestRequirements(output, components, manifest_components, native).write()


if __name__ == "__main__":
    selected, native = None, None
    arguments = sys.argv[3:]
    if len(sys.argv) >= 4 and sys.argv[1] == "--manifests-native":
        native, arguments = sys.argv[3], sys.argv[4:]
    if len(sys.argv) >= 4 and sys.argv[1] == "--manifests-selected":
        selected, arguments = sys.argv[3].split(";"), sys.argv[4:]
    if (
        len(sys.argv) < 3
        or sys.argv[1] not in ("--manifests", "--manifests-selected", "--manifests-native")
        or (sys.argv[1] in ("--manifests-selected", "--manifests-native") and len(sys.argv) < 4)
        or len(arguments) % 2
    ):
        raise SystemExit("Expected --manifests OUTPUT [NAME DIRECTORY ...]")
    esp_idf_manifest_requirements(sys.argv[2], arguments, selected, native)
