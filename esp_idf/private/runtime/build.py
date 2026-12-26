"""Forward-only execution backend for BUILD-owned image.

CMake configures metadata only. This adapter executes the selected compiler,
archiver and SDK generators directly; it never executes Ninja or a nested Bazel.
Compilation plans expand into independently cached Bazel compiler/archive actions.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from esp_idf.private.common.serialization import esp_idf_digest, esp_idf_write_json
from esp_idf.private.common.paths import esp_idf_expand
from esp_idf.private.importer.common import ESP_IDF_APP_DESCRIPTOR_TEXT_BYTES, EspIdfDiagnostics
from esp_idf.private.importer.component_catalog import esp_idf_catalog_solve
from esp_idf.private.importer.component_manifest import esp_idf_catalog_environment
from esp_idf.private.importer.harness import esp_idf_cmake_input_token, esp_idf_kconfig_directories
from esp_idf.private.importer.lock_import import esp_idf_refresh
from esp_idf.private.importer.managed_components import esp_idf_configure
from esp_idf.private.importer.model import (
    esp_idf_native_toolchain_options,
    esp_idf_sdk_closure,
)

from . import tools
from .kconfig_conditions import esp_idf_kconfig_matches
from .launch import esp_idf_driver


def esp_idf_active_nodes(nodes, roots, values, defer_unknown=False):
    """Follow declared edges only; disabled branches do not contribute semantics."""
    ordered, sdk, visiting, seen = [], [], set(), set()

    def esp_idf_visit(key):
        if key.startswith("sdk:"):
            if key[4:] not in sdk:
                sdk.append(key[4:])
            return
        if key in visiting:
            raise ValueError("Cyclic BUILD component dependency: " + key)
        if key in seen:
            return
        if key not in nodes:
            raise ValueError("Missing declared component: " + key)
        node = nodes[key]
        if node["type"] == "dependency_group" and not esp_idf_kconfig_matches(
            node.get("kconfig_conditions", []), values, defer_unknown
        ):
            return
        visiting.add(key)
        for dependency in node.get("deps", []) + node.get("local_deps", []):
            esp_idf_visit(dependency)
        visiting.remove(key)
        seen.add(key)
        ordered.append(key)

    for root in roots:
        esp_idf_visit(root)
    return ordered, sdk


def esp_idf_native_requirements(node, manifests, sdk_components=None, resolved_components=None):
    """Keep original manifest scopes and the owning declaration's local boundary."""
    if node.get("type") == "import":
        available = sdk_components or {}
        if node.get("sdk"):
            names = [name for name in node["candidates"] if name in available] if node["all_components"] else [node["name"]]
            missing = [name for name in names if name not in available]
            if missing:
                raise ValueError("Unavailable SDK component: " + ", ".join(missing))
            return dict(public=names, local=[])
        if not node["all_components"]:
            name = (resolved_components or {}).get(node["identity"])
            if name not in available:
                raise ValueError("Unavailable manifest component: " + node["identity"])
            return dict(public=[name], local=[])
    public = [dep[4:] for dep in node.get("deps", []) if dep.startswith("sdk:")]
    local = [dep[4:] for dep in node.get("local_deps", []) if dep.startswith("sdk:")]
    for field in ("manifests", "local_manifests"):
        for label in node.get(field, []):
            if label not in manifests:
                raise ValueError("Manifest was not configured: " + label)
            for scope in ("public", "private"):
                destination = (
                    public if field == "manifests" and scope == "public" else local
                )
                for identity in manifests[label][scope]:
                    name = (resolved_components or {}).get(identity)
                    if name is None or name not in (sdk_components or {}):
                        raise ValueError("Unavailable manifest component: " + identity)
                    destination.append(name)
    return dict(public=list(dict.fromkeys(public)), local=list(dict.fromkeys(local)))


def esp_idf_selected_components(profile, nodes, roots):
    """Use one active native/import selection for generator and compiler planning."""
    active, sdk_roots = esp_idf_active_nodes(nodes, roots, profile["config_values"])
    requirements = {}
    for key in active:
        item = esp_idf_native_requirements(nodes[key], profile.get("manifests", {}), profile["sdk_components"], profile.get("resolved_components", {}))
        requirements[key] = item
        sdk_roots += item["public"] + item["local"]
    selected = esp_idf_sdk_closure(profile, sdk_roots + profile["default_closure"])
    return active, requirements, selected


def esp_idf_validate_embedded(nodes, active):
    """Reject conflicting aliases only among selected embedded declarations."""
    owners = {}
    for key in active:
        resource = nodes[key].get("embedded")
        if resource is None:
            continue
        for symbol in tools.esp_idf_embedded_symbols(resource["logical_name"]):
            if symbol in owners and owners[symbol] != key:
                raise ValueError(
                    "Embedded symbol collision: "
                    + symbol
                    + " ("
                    + owners[symbol]
                    + ", "
                    + key
                    + ")"
                )
            owners[symbol] = key


class EspIdfConfigureSession:
    """One BUILD configuration with distinct preliminary and final convergence."""

    def __init__(self, spec):
        self.spec = spec

    def prepare(self):
        self.diagnostics = EspIdfDiagnostics()
        self.sdk = Path(self.spec["sdk"]).absolute()
        os.environ["PYTHONPATH"] = os.pathsep.join(
            str(Path(path).absolute())
            for path in os.environ.get("PYTHONPATH", "").split(os.pathsep)
            if path
        )
        self.output = Path(self.spec["directory"])
        self.output.mkdir(parents=True, exist_ok=True)
        self.declarations = self.spec["declarations"]
        self.imports = dict(self.spec["imports"])
        self.catalogs = [
            json.loads(Path(path).read_text()) for path in self.spec.get("catalogs", [])
        ]
        os.environ.update(esp_idf_catalog_environment(self.catalogs))
        self.components = {
            item["name"]: str(Path(item["root"]).absolute())
            for item in self.imports.values()
        }
        if len(self.components) != len(self.imports):
            raise ValueError("Duplicate imported component names")
        self.provided = {
            item["identity"]: {
                "path": str(Path(item["root"], "idf_component.yml").absolute()),
                "label": key,
            }
            for key, item in self.imports.items()
            if Path(item["root"], "idf_component.yml").is_file()
        }
        if len(self.provided) != sum(
            Path(item["root"], "idf_component.yml").is_file()
            for item in self.imports.values()
        ):
            raise ValueError("Duplicate provided component identities")

    def environment(self):
        version_file = self.sdk / "version.txt"
        self.sdk_version = (
            version_file.read_text().strip() if version_file.exists() else ""
        )
        numeric = re.match(r"v?(\d+)\.(\d+)(?:\.(\d+))?", self.sdk_version)
        os.environ.update(
            IDF_PATH=str(self.sdk),
            IDF_TARGET=self.spec["chip"],
            IDF_VERSION=".".join([numeric[1], numeric[2], numeric[3] or "0"])
            if numeric
            else "",
            IDF_COMPONENT_CACHE_PATH=str(self.work / "component-cache"),
            IDF_COMPONENT_CHECK_NEW_VERSION="0",
        )
        os.environ["HOME"] = str(self.work / "home")
        self.base = dict(
            sdk=str(self.sdk),
            chip=self.spec["chip"],
            version=self.sdk_version,
            home=str(self.work / "home"),
            download=False,
            provided=self.provided,
            build_system=self.spec["build_system"],
            environment={},
        )

    def preliminary(self):
        # Kconfig/manifest convergence remains bounded and uses declared sources.
        seen = set()
        previous_signature = None
        self.managed = {"profiles": {"build": {}}, "roots": {}}
        # Eight is a module convergence budget, not an SDK component-count cap.
        for attempt in range(8):
            preliminary = self.diagnostics.call(
                "kconfig",
                esp_idf_configure,
                dict(
                    self.base,
                    work=str(self.work / ("kconfig-" + str(attempt))),
                    component_roots=list(self.components.values()),
                    defaults=[str(Path(p).absolute()) for p in self.spec["defaults"]],
                    kconfigs=[str(Path(p).absolute()) for p in self.spec["kconfigs"]],
                    project_kconfigs=[str(Path(p).absolute()) for p in self.spec["project_kconfigs"]],
                ),
            )
            active, _ = esp_idf_active_nodes(
                self.declarations["nodes"],
                self.declarations["roots"],
                preliminary["values"],
                defer_unknown=True,
            )
            selected_labels = list(
                dict.fromkeys(
                    label
                    for key in active
                    for field in ("manifests", "local_manifests")
                    for label in self.declarations["nodes"][key].get(field, [])
                )
            )
            manifests = [
                dict(
                    self.declarations["manifests"][label],
                    path=str(
                        Path(self.declarations["manifests"][label]["path"]).absolute()
                    ),
                )
                for label in selected_labels
            ]
            if not manifests:
                break
            profile = self.diagnostics.call(
                "manifests",
                esp_idf_catalog_solve,
                self.sdk,
                manifests,
                self.imports,
                self.catalogs,
                preliminary["values"],
                os.environ["IDF_VERSION"],
            )
            self.managed = dict(profiles={"build": profile}, roots={})
            self.components = {
                item["name"]: str(Path(item["root"]).absolute())
                for item in self.imports.values()
            }
            self.components.update(
                {name: item["path"] for name, item in profile["source_roots"].items()}
            )
            signature = esp_idf_digest(
                dict(
                    values=preliminary["values"],
                    resolved=profile["resolved_sources"],
                    conditions=profile["source_conditions"],
                    roots=profile["manifests"],
                )
            )
            if signature == previous_signature:
                break
            if signature in seen:
                raise ValueError("Cyclic manifest/Kconfig configuration")
            seen.add(signature)
            previous_signature = signature
        else:
            raise ValueError("Manifest/Kconfig configuration did not converge")

    def request(self):
        config = dict(
            project=self.spec.get("project"),
            defaults=self.spec["defaults"],
            defaults_paths=[str(Path(p).absolute()) for p in self.spec["defaults"]],
            kconfigs=self.spec["kconfigs"],
            project_kconfigs=self.spec["project_kconfigs"],
            kconfig_root_paths=[str(Path(p).absolute()) for p in self.spec["kconfigs"] + self.spec["project_kconfigs"]],
            kconfig_root_roles=["component"] * len(self.spec["kconfigs"]) + ["project"] * len(self.spec["project_kconfigs"]),
            kconfig_directories=[
                str(Path(p).absolute())
                for p in self.spec.get("kconfig_directories", [])
            ],
            cmake_inputs={str(Path(source).absolute()): resource["path"] for source, resource in self.spec.get("cmake_resources", {}).items()},
            project_name=self.spec["project_name"],
            project_version=self.spec["project_version"],
            project_scope=self.spec["project_scope"],
            project_directory=self.spec["project_directory"],
        )
        if self.spec.get("tee"):
            config["tee"] = dict(self.spec["tee"])
            config["tee"]["service_yaml"] = [str(Path(path).absolute()) for path in config["tee"]["service_yaml"]]
            if config["tee"].get("partition_table"):
                config["tee"]["partition_table"] = str(Path(config["tee"]["partition_table"]).absolute())
        if self.spec.get("signing"):
            config["signing"] = dict(self.spec["signing"])
            if config["signing"].get("public_key"):
                config["signing"]["public_key"] = str(Path(config["signing"]["public_key"]).absolute())
        args = argparse.Namespace(
            repo=self.sdk,
            requirements=Path(self.spec["requirements"]),
            sdk=self.sdk,
            chip=self.spec["chip"],
            compiler=Path(self.spec["compiler"]),
            cmake=Path(self.spec["cmake"]),
            ninja=Path(self.spec["ninja"]),
            build_system=self.spec["build_system"],
            configurations={"build": config},
            component=list(self.components.items()),
            source_root=[],
            managed_components=self.managed,
            work_dir=self.work / "import",
            tool_environment={
                key: str(Path(value).absolute()) if Path(value).exists() else value
                for key, value in self.spec["tool_environment"].items()
            },
            output=None,
            repository=False,
            check=False,
        )
        args.textual_inputs = {}
        if "source_files" in self.spec:
            trees = set(self.spec.get("source_directories", []))
            args.declared_files = [
                str(Path(name).absolute())
                for name in self.spec["source_files"]
                if name not in trees
            ]
            args.declared_files += [
                str(child.absolute())
                for name in trees
                for child in Path(name).rglob("*")
                if child.is_file()
            ]
        args.diagnostics = self.diagnostics
        return args

    def final(self, args):
        final_seen = set()
        # Same bounded convergence policy as preliminary Kconfig/CMake selection.
        for final_attempt in range(8):
            args.work_dir = self.work / ("import-" + str(final_attempt))
            args.component = list(self.components.items())
            args.managed_components = self.managed
            args.textual_inputs = {}
            model = self.diagnostics.call("metadata", esp_idf_refresh, args)
            values = model["profiles"]["build"]["config_values"]
            active, _ = esp_idf_active_nodes(
                self.declarations["nodes"], self.declarations["roots"], values
            )
            labels = list(
                dict.fromkeys(
                    label
                    for key in active
                    for field in ("manifests", "local_manifests")
                    for label in self.declarations["nodes"][key].get(field, [])
                )
            )
            if not labels and not self.managed["profiles"]["build"].get("manifests"):
                break
            final_manifests = [
                dict(
                    self.declarations["manifests"][label],
                    path=str(
                        Path(self.declarations["manifests"][label]["path"]).absolute()
                    ),
                )
                for label in labels
            ]
            resolved = esp_idf_catalog_solve(
                self.sdk,
                final_manifests,
                self.imports,
                self.catalogs,
                values,
                os.environ["IDF_VERSION"],
            )
            fields = [
                "manifests",
                "resolved_sources",
                "resolved_components",
                "source_conditions",
                "source_requirements",
            ]
            expected = esp_idf_digest(
                {key: self.managed["profiles"]["build"].get(key, {}) for key in fields}
            )
            actual = esp_idf_digest({key: resolved[key] for key in fields})
            if actual == expected:
                if resolved["missing"]:
                    raise ValueError(
                        "Unknown final manifest Kconfig symbols: "
                        + ", ".join(resolved["missing"])
                    )
                break
            signature = esp_idf_digest(dict(values=values, resolution=actual))
            if signature in final_seen:
                raise ValueError("Cyclic final manifest/CMake configuration")
            final_seen.add(signature)
            self.managed = dict(profiles={"build": resolved}, roots={})
            self.components = {
                item["name"]: str(Path(item["root"]).absolute())
                for item in self.imports.values()
            }
            self.components.update(
                {name: item["path"] for name, item in resolved["source_roots"].items()}
            )
        else:
            raise ValueError("Final manifest/CMake configuration did not converge")
        return model

    def materialize(self, args, model):
        esp_idf_write_json(self.output / "textual_inputs.json", args.textual_inputs)
        self.profile = model["profiles"]["build"]
        self.roots = {
            "$IDF": self.spec["sdk"],
            "$GEN": str(self.output),
            "$PROJECT": self.spec["project_directory"] or ".",
            **{
                "$COMPONENT_" + name: str(Path(path).relative_to(Path.cwd()))
                for name, path in self.components.items()
            },
            **{
                "$KCONFIG_" + str(i): str(parent)
                for i, parent in enumerate(
                    esp_idf_kconfig_directories(
                        self.spec["kconfigs"] + self.spec["project_kconfigs"], self.spec.get("kconfig_directories", [])
                    )
                )
            },
        }
        self.roots.update({"$PYTHON": "__worker_python__", "$CMAKE": self.spec["cmake"]})
        self.roots.update({esp_idf_cmake_input_token(resource["path"]): source for source, resource in self.spec.get("cmake_resources", {}).items()})
        if self.spec.get("project"):
            self.roots["$PROJECT_IMPORT"] = self.spec["project"]["root"]
        if self.spec.get("signing", {}).get("public_key"):
            self.roots["$SIGNING_PUBLIC"] = self.spec["signing"]["public_key"]
        self.roots.update(
            {
                "$PROJECT_NAME": self.profile["project_name"][:ESP_IDF_APP_DESCRIPTOR_TEXT_BYTES - 1]
                .replace("\\", "\\\\")
                .replace('"', '\\"'),
                "$PROJECT_VERSION": self.profile["project_version"][:ESP_IDF_APP_DESCRIPTOR_TEXT_BYTES - 1]
                .replace("\\", "\\\\")
                .replace('"', '\\"'),
            }
        )
        source_lists = {
            key: str(self.output / filename)
            for key, filename in {
                "COMPONENT_KCONFIGS": "kconfigs.in",
                "COMPONENT_KCONFIGS_PROJBUILD": "kconfigs_projbuild.in",
                "COMPONENT_KCONFIGS_EXCLUDED": "kconfigs_excluded.in",
                "COMPONENT_KCONFIGS_PROJBUILD_EXCLUDED": "kconfigs_projbuild_excluded.in",
            }.items()
        }
        (self.output / "config").mkdir(parents=True, exist_ok=True)
        request = dict(
            roots=self.roots,
            environment={
                key: esp_idf_expand(value, self.roots)
                for key, value in self.profile["environment"].items()
            },
            source_lists=source_lists,
            defaults=self.spec["defaults"],
            sdkconfig=str(self.output / "sdkconfig"),
            header=str(self.output / "config/sdkconfig.h"),
            json=str(self.output / "config/sdkconfig.json"),
            env=str(self.output / "config.env"),
            contract=self.profile["config_sha256"],
        )
        if self.profile.get("kconfig_script"):
            request["script"] = esp_idf_expand(
                self.profile["kconfig_script"], self.roots
            )
        if self.spec.get("project"):
            # Imported projects may suppress Kconfig regeneration (e.g. non-OS
            # projects). Publish their actual, independently prepared outputs.
            tools._esp_idf_config_environment(request)
            source = args.configured_directories["build"]
            for relative in ("sdkconfig", "config/sdkconfig.h", "config/sdkconfig.json", "config/sdkconfig.cmake"):
                shutil.copyfile(source / relative, self.output / relative)
            resolved = json.loads((self.output / "config/sdkconfig.json").read_text())
            if esp_idf_digest(resolved) != self.profile["config_sha256"]:
                raise ValueError("Imported project Kconfig output differs from its model")
        else:
            self.diagnostics.call("materialize_kconfig", tools._esp_idf_config, request)

    def support(self, args, model):
        for logical, content in self.profile.get("configure_files", {}).items():
            if not logical.startswith("$GEN/") or ".." in Path(logical).parts:
                raise ValueError("Invalid configured TEE interface path")
            target = self.output / logical.removeprefix("$GEN/")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
        for path, content in self.profile.get("specs", {}).items():
            target = self.output / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
        for logical, origin in self.profile.get("configure_links", {}).items():
            target = Path(esp_idf_expand(logical, self.roots))
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(esp_idf_expand(origin, self.roots), target)
        # Paths remain execroot-relative and independent of the configure sandbox.
        model["execution_roots"] = self.roots
        model["cmake_resources"] = self.spec.get("cmake_resources", {})
        model["build_system"] = self.spec["build_system"]
        model["machine"] = esp_idf_native_toolchain_options(model)
        esp_idf_write_json(self.spec["model"], model)
        if self.spec.get("diagnostics"):
            self.diagnostics.report("configure", indexed_files=len(args.textual_inputs))

    def run(self):
        self.prepare()
        with tempfile.TemporaryDirectory(prefix="esp-idf-configure-") as temporary:
            self.work = Path(temporary)
            self.environment()
            self.preliminary()
            args = self.request()
            model = self.final(args)
            self.materialize(args, model)
            self.support(args, model)


def esp_idf_configure_action(spec):
    EspIdfConfigureSession(spec).run()


def esp_idf_load_model(spec):
    model = json.loads(Path(spec["model"]).read_text())
    profile = model["profiles"]["build"]
    roots = dict(
        model["execution_roots"],
        **{"$GEN": spec.get("directory", model["execution_roots"]["$GEN"])},
    )
    os.environ.update(spec["tool_environment"])
    return model, profile, roots


def esp_idf_run(arguments):
    result = subprocess.run(arguments)
    if result.returncode:
        raise ValueError(
            f"SDK tool {arguments[0]} exited with status {result.returncode}"
        )


def esp_idf_producer_support(recipes, support):
    """Bind generated files/directories read by this producer closure only."""
    references = set()
    for recipe in recipes.values():
        words = recipe["inputs"] + [word for command in recipe["commands"] for word in command["argv"][1:]]
        for word in words:
            for value in word.split(";"):
                value = value.split("=", 1)[-1] if not value.startswith("$GEN") else value
                if (value == "$GEN" or value.startswith("$GEN/")) and value not in recipes:
                    references.add(value.rstrip("/"))
    return {relative: source for relative, source in support.items()
        if any("$GEN/" + relative == value or ("$GEN/" + relative).startswith(value + "/") for value in references)}


def esp_idf_generator_plan_action(spec):
    """Project connected producer closures and expose complete File bindings."""
    model, profile, roots = esp_idf_load_model(spec)
    stage = spec.get("stage", "compile")
    recipes = profile.get("native_producers", {})
    artifacts = [item for item in profile.get("artifacts", []) if item["role"] == ("layout" if stage == "layout" else "flash") and item["binding"] != "image"] if stage != "compile" else []
    if stage != "compile":
        required = {item["output"] for item in artifacts if item["binding"] == "producer"}
    else:
        _, _, selected = esp_idf_selected_components(profile, spec["nodes"], spec["roots"])
        required = set()
        for key, component in profile["components"].items():
            if key.split("/")[1] not in selected:
                continue
            for group in model["components"][component]["groups"]:
                required.update(value for value in group["srcs"] + group.get("inputs", []) if value in recipes)
    from esp_idf.private.importer.producers import esp_idf_producer_closure

    required = set(esp_idf_producer_closure(recipes, required))
    groups = []
    for value in sorted(required):
        connected = set(recipes[value]["outputs"] + recipes[value]["dependencies"])
        overlap = [group for group in groups if group.intersection(connected)]
        for group in overlap:
            groups.remove(group)
            connected.update(group)
        groups.append(connected)
    output = Path(spec["output"])
    output.mkdir(parents=True, exist_ok=True)
    support = {path.relative_to(spec["directory"]).as_posix(): str(path) for path in sorted(Path(spec["directory"]).rglob("*")) if path.is_file() and path.name != "textual_inputs.json"}

    def emit(identity, recipe, inputs, outputs):
        esp_idf_write_json(output / "recipes" / identity / "recipe.json", recipe)
        for kind, paths in (("inputs", inputs), ("outputs", outputs)):
            for path in sorted(set(paths)):
                marker = output / kind / identity / path
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.touch()

    if stage == "publication":
        emit("index", dict(publication_index=artifacts, tool_environment={}), [], ["index.json"])
    for artifact in artifacts:
        if artifact["binding"] == "file":
            source = esp_idf_expand(artifact["source"], roots)
            relative = artifact["output"].removeprefix("$GEN/")
            identity = hashlib.sha256(artifact["output"].encode()).hexdigest()
            emit(identity, dict(copies={relative: source}, tool_environment={}), [source], [relative])
    if stage == "compile" and support:
        emit("configuration", dict(copies=support, tool_environment={}), support.values(), support)
    for group in groups:
        projected = {value: recipes[value] for value in sorted(group)}
        if any(command.get("file_metadata") for recipe in projected.values() for command in recipe["commands"]):
            timestamp = spec.get("file_timestamp")
            if type(timestamp) is not int or timestamp < 0:
                raise ValueError("FATFS PRESERVE_TIME requires an explicit esp_idf_config(file_timestamp=...) in UTC Unix seconds")
            projected = {value: dict(recipe, commands=[dict(command, file_timestamp=timestamp) if command.get("file_metadata") else command for command in recipe["commands"]]) for value, recipe in projected.items()}
        identity = hashlib.sha256("\n".join(sorted(group)).encode()).hexdigest()
        text = json.dumps(projected, sort_keys=True)
        bindings = {token: root for token, root in roots.items() if token in text or token in ("$GEN", "$PYTHON", "$CMAKE")}
        input_names = {esp_idf_cmake_input_token(resource["path"]): Path(resource["path"]).name for resource in model.get("cmake_resources", {}).values() if esp_idf_cmake_input_token(resource["path"]) in bindings}
        group_support = esp_idf_producer_support(projected, support)
        inputs = list(group_support.values())
        for recipe in projected.values():
            for value in recipe["inputs"]:
                if value.startswith("$GEN/"):
                    if value not in recipes:
                        inputs.append(esp_idf_expand(value, roots))
                else:
                    inputs.append(esp_idf_expand(value, roots))
        emit(identity, dict(recipes=projected, execution_roots=bindings, support=sorted(group_support), input_names=input_names, tool_environment=spec["tool_environment"]), inputs, [value.removeprefix("$GEN/") for value in group])


@dataclass(frozen=True)
class EspIdfNativeContext:
    """One node's compile inputs, independent of session traversal order."""

    node: dict
    includes: list[str]
    defines: list[str]
    options: list[str]
    quote_includes: list[str]
    system_includes: list[str]
    headers: list[str]
    requirements: list[str]
    sdk_contexts: list[dict]


class EspIdfPlanningSession:
    """Project active SDK/native graphs into stable unit and archive recipes."""

    def __init__(self, spec):
        self.spec = spec

    def prepare(self):
        self.model, self.profile, self.roots = esp_idf_load_model(self.spec)
        self.roots["$GEN"] = self.spec["generated"]
        self.output = Path(self.spec["output"])
        self.output.mkdir(parents=True, exist_ok=True)
        self.nodes = self.spec["nodes"]
        self.active, self.sdk_by_node, self.selected = esp_idf_selected_components(self.profile, self.nodes, self.spec["roots"])
        esp_idf_validate_embedded(self.nodes, self.active)
        self.manifests = self.profile.get("manifests", {})
        self.selected_keys = {
            key
            for key in self.profile["components"]
            if key.split("/")[1] in self.selected
        }
        self.archives, self.members = {}, {}
        from .compilation import EspIdfCompilePlan

        self.diagnostics = EspIdfDiagnostics()
        self.plan = self.diagnostics.call(
            "inventory", EspIdfCompilePlan, self.spec, self.model, self.roots
        )
        self.generated = Path(self.spec["generated"])

    def compile(self, source, options, includes, defines, identity, candidates=()):
        return self.diagnostics.call(
            "units",
            self.plan.unit,
            source,
            options,
            includes,
            defines,
            identity,
            candidates,
        )

    def archive(self, key):
        if key in self.archives:
            return
        description = self.model["components"][self.profile["components"][key]]
        objects = {}
        for child in description["object_archives"]:
            self.archive(child)
            objects.update(self.members[child])
        for group in description["groups"]:
            settings = self.model["settings"][group["settings"]]
            objects.update(
                (source, self.sdk_source(source, key, group, settings))
                for source in group["srcs"]
            )
        if set(objects) != set(description["members"]):
            raise ValueError("Archive members differ from configured model: " + key)
        self.archives[key] = self.plan.archive(
            key, [objects[name] for name in description["members"]],
            [description["member_names"][name] for name in description["members"]] if "member_names" in description else None,
        )
        self.members[key] = objects

    def native_node(self, key):
        node = self.nodes[key]
        if node["type"] in ("dependency_group", "import"):
            children = [
                self.interfaces[dep]
                for dep in node.get("deps", [])
                if dep in self.interfaces
            ]
            self.interfaces[key] = {
                name: list(
                    dict.fromkeys(value for child in children for value in child[name])
                )
                for name in (
                    "includes",
                    "quote_includes",
                    "system_includes",
                    "defines",
                    "headers",
                    "header_inputs",
                    "sdk",
                )
            }
            self.interfaces[key]["sdk"] = list(dict.fromkeys(
                self.sdk_by_node[key]["public"] + self.interfaces[key]["sdk"]
            ))
            # A grouping node has no compilation owner: original private
            # manifest requirements are consumed by its immediate component,
            # while remaining absent from that component's exported interface.
            self.interfaces[key]["manifest_private_sdk"] = list(dict.fromkeys(
                self.sdk_by_node[key]["local"] + [
                    name for child in children for name in child.get("manifest_private_sdk", [])
                ]
            ))
            return
        includes, defines, options = (
            list(node.get("includes", [])),
            list(node.get("defines", [])),
            list(node.get("copts", [])),
        )
        quote_includes, system_includes = (
            list(node.get("quote_includes", [])),
            list(node.get("system_includes", [])),
        )
        headers = list(node.get("hdrs", []))
        # Public headers may include internal files, including through macros.
        # Carry input membership separately from the public header interface.
        header_inputs = (
            node.get("srcs", []) + node.get("textual_inputs", []) if headers else []
        )
        public_sdk = list(self.sdk_by_node[key]["public"])
        manifest_private_sdk = []
        for dependency in node.get("deps", []):
            if dependency in self.interfaces:
                interface = self.interfaces[dependency]
                includes += interface["includes"]
                defines += interface["defines"]
                quote_includes += interface["quote_includes"]
                system_includes += interface["system_includes"]
                public_sdk += interface["sdk"]
                manifest_private_sdk += interface.get("manifest_private_sdk", [])
                headers += interface["headers"]
                header_inputs += interface["header_inputs"]
        self.interfaces[key] = dict(
            includes=list(dict.fromkeys(includes)),
            quote_includes=list(dict.fromkeys(quote_includes)),
            system_includes=list(dict.fromkeys(system_includes)),
            defines=list(dict.fromkeys(defines)),
            headers=list(dict.fromkeys(headers)),
            header_inputs=list(dict.fromkeys(header_inputs)),
            sdk=list(dict.fromkeys(public_sdk)),
        )
        # Local interfaces are compiler inputs of this node, never exports.
        includes = list(includes) + node.get("local_includes", [])
        defines, quote_includes, system_includes = (
            list(defines),
            list(quote_includes),
            list(system_includes),
        )
        headers = list(headers) + list(header_inputs) + node.get("textual_inputs", [])
        local_sdk = list(self.sdk_by_node[key]["local"]) + manifest_private_sdk
        for dependency in node.get("local_deps", []):
            if dependency in self.interfaces:
                interface = self.interfaces[dependency]
                includes += interface["includes"]
                defines += interface["defines"]
                quote_includes += interface["quote_includes"]
                system_includes += interface["system_includes"]
                headers += interface["headers"]
                headers += interface["header_inputs"]
                local_sdk += interface["sdk"] + interface.get("manifest_private_sdk", [])
        requirements = list(dict.fromkeys(public_sdk + local_sdk))
        sdk_contexts = [
            self.profile["sdk_components"][name]["public_context"]
            for name in requirements
        ]
        context = EspIdfNativeContext(
            node,
            includes,
            defines,
            options,
            quote_includes,
            system_includes,
            headers,
            requirements,
            sdk_contexts,
        )
        objects = []
        for source in node.get("srcs", []):
            objects.append(self.native_source(key, source, context))
        if node["type"] == "cc":
            self.ordinary += node.get("archives", [])
            self.linkopts += node.get("linkopts", [])
        if objects or node["type"] == "component":
            name = (
                "build/"
                + hashlib.sha256(key.encode()).hexdigest()
                + "/lib"
                + re.sub(r"[^A-Za-z0-9_]", "_", node["name"])
                + ".a"
            )
            target = self.plan.archive(name, objects)
            if node["type"] == "cc" or node.get("alwayslink", False):
                self.ordinary.append(
                    dict(path=str(target), alwayslink=node.get("alwayslink", False))
                )
            else:
                self.archives[name] = str(target)

    def native_source(self, key, source, context):
        languages = {
            ".c": "C",
            ".cc": "CXX",
            ".cpp": "CXX",
            ".cxx": "CXX",
            ".s": "ASM",
            ".S": "ASM",
        }
        language = languages.get(Path(source).suffix)
        if language is None:
            raise ValueError("Unsupported native translation unit: " + source)
        if context.node["type"] == "cc":
            settings = dict(
                options=self.machine["target_flags"]
                + (self.machine["c_flags"] if language == "C" else [])
                + ["-ffunction-sections", "-fdata-sections"]
                + {"fastbuild": ["-Og"], "dbg": ["-O0", "-g"], "opt": ["-O2"]}.get(
                    context.node.get("compilation_mode", "fastbuild"), []
                ),
                includes=[],
                defines=[],
            )
        else:
            settings = self.profile["application_settings"][language]
        selected_options = [
            esp_idf_expand(value, self.roots) for value in settings["options"]
        ]
        selected_includes = context.includes + [
            esp_idf_expand(value, self.roots) for value in settings["includes"]
        ]
        selected_defines = (
            context.defines
            + context.node.get("local_defines", [])
            + [esp_idf_expand(value, self.roots) for value in settings["defines"]]
        )
        for sdk_context in context.sdk_contexts:
            selected_includes += [
                esp_idf_expand(value, self.roots)
                for value in sdk_context[language]["includes"]
            ]
            selected_defines += [
                esp_idf_expand(value, self.roots)
                for value in sdk_context[language]["defines"]
            ]
            selected_options += [
                esp_idf_expand(value, self.roots)
                for value in sdk_context[language]["options"]
            ]
        if language == "CXX" and context.node.get("cxx_standard"):
            selected_options = [
                value for value in selected_options if not value.startswith("-std=")
            ]
            selected_options.append("-std=gnu++" + str(context.node["cxx_standard"]))
        selected_options += context.options
        selected_options += ["-iquote" + value for value in context.quote_includes]
        selected_options += ["-isystem" + value for value in context.system_includes]
        candidates = (
            context.headers
            + self.profile.get("application_inputs", [])
            + [
                header
                for name in context.requirements
                for header in self.profile["sdk_components"][name].get("headers", [])
            ]
        )
        return self.compile(
            source,
            selected_options,
            list(dict.fromkeys(selected_includes)),
            list(dict.fromkeys(selected_defines)),
            key + ":" + source,
            candidates,
        )

    def publish(self):
        # Only publish logical paths inside the archive tree; action sandboxes differ.
        if self.spec.get("image_recipe"):
            esp_idf_write_json(self.spec["image_recipe"], dict(schema=1, arguments=self.profile["image"]["arguments"]))
        esp_idf_write_json(
            self.spec["index"],
            dict(
                selected=self.selected,
                archives={
                    key: str(Path(path).relative_to(self.spec["archives"]))
                    for key, path in self.archives.items()
                },
                ordinary=[
                    dict(
                        item,
                        path=str(Path(item["path"]).relative_to(self.spec["archives"])),
                        internal=True,
                    )
                    if Path(item["path"]).is_relative_to(self.spec["archives"])
                    else dict(item, internal=False)
                    for item in self.ordinary
                ],
                **({"opaque_link_inputs": True} if self.plan.opaque_link_inputs else {}),
                linkopts=self.linkopts,
                link_inputs=sorted({path for key in self.active for path in self.nodes[key].get("link_inputs", [])}),
                **(
                    {
                        "fragments": list(
                            dict.fromkeys(
                                fragment
                                for key in self.active
                                for fragment in self.nodes[key].get(
                                    "linker_fragments", []
                                )
                            )
                        )
                    }
                    if any(
                        self.nodes[key].get("linker_fragments") for key in self.active
                    )
                    else {}
                ),
            ),
        )

        if self.spec.get("diagnostics"):
            self.diagnostics.report(
                "plan",
                reads=self.plan.textual.reads,
                bytes_read=self.plan.textual.bytes_read,
                graph_visits=self.plan.graph.visits,
                input_sets=len(self.plan.input_sets),
                scopes=len(self.plan.header_scopes),
            )

    def sdk_source(self, source, key, group, settings):
        path = esp_idf_expand(source, self.roots)
        if source.startswith("$GEN/") and path not in self.plan.files:
            raise ValueError("Generated source has no supported producer: " + source)
        return self.compile(
            path,
            [esp_idf_expand(value, self.roots) for value in settings["options"]],
            [esp_idf_expand(value, self.roots) for value in settings["includes"]],
            [esp_idf_expand(value, self.roots) for value in settings["defines"]],
            key + ":" + source,
            group.get("inputs", []) + ([str(self.generated / value.removeprefix("$GEN/")) for recipe in self.profile.get("native_producers", {}).values() if source in recipe["outputs"] for value in recipe["dependencies"]] if source.startswith("$GEN/") else []),
        )

    def run(self):
        self.prepare()
        for key in self.profile["components"]:
            if key in self.selected_keys:
                self.archive(key)
        self.interfaces, self.ordinary, self.linkopts = {}, [], []
        self.machine = self.model["machine"]["toolchains"][
            self.model["machine"]["contexts"][self.model["profile_contexts"]["build"]]
        ]
        for key in self.active:
            self.native_node(key)
        self.plan.finish()
        self.publish()


def esp_idf_plan_action(spec):
    EspIdfPlanningSession(spec).run()


def esp_idf_owner(path, profile):
    matches = [
        (len(node["root"]), name)
        for name, node in profile["sdk_components"].items()
        if path == node["root"] or path.startswith(node["root"] + "/")
    ]
    return max(matches)[1] if matches else ""


def esp_idf_selected_profile(profile, selected, archives):
    """Project link recipes onto the selected strong component closure."""
    result = dict(profile)
    sequence = []
    for value, owner in zip(profile["link"], profile["link_owners"]):
        if value in profile["components"]:
            if value in archives:
                sequence.append(value)
        elif owner and not set(selected).intersection(
            owner if isinstance(owner, list) else [owner]
        ):
            continue
        elif (
            esp_idf_owner(value, profile)
            and esp_idf_owner(value, profile) not in selected
        ):
            continue
        else:
            sequence.append(value)
    result["link"] = sequence
    result["fragments"] = [
        value
        for value in profile["fragments"]
        if not esp_idf_owner(value, profile)
        or esp_idf_owner(value, profile) in selected
    ]
    result["ldgen_libraries"] = [
        value
        for value in profile["ldgen_libraries"]
        if value in archives or esp_idf_owner(value, profile) in selected
    ]
    return result


class EspIdfLinkSession:
    """Resolve one link plan, materialize its producers and execute the driver."""

    def __init__(self, spec):
        self.spec = spec
        if "link_profile" in spec:
            profile, self.roots = spec["link_profile"], spec["execution_roots"]
            os.environ.update(spec["tool_environment"])
        else:
            _, profile, self.roots = esp_idf_load_model(spec)
        tree = Path(spec["archives"])
        self.index = spec["index_data"] if "index_data" in spec else json.loads(Path(spec["index"]).read_text())
        self.archives = {
            key: str(tree / path) for key, path in self.index["archives"].items()
        }
        self.selected = set(self.index["selected"])
        self.ordinary = [
            dict(
                item,
                path=str(tree / item["path"]) if item["internal"] else item["path"],
            )
            for item in self.index["ordinary"]
        ]
        self.local = [key for key in self.archives if key not in profile["components"]]
        self.profile = esp_idf_selected_profile(profile, self.selected, self.archives)
        self.profile["fragments"] = list(self.profile["fragments"]) + self.index.get(
            "fragments", []
        )

    def _sequence(self):
        sequence = list(self.profile["link"])
        first = next(
            (
                i
                for i, value in enumerate(sequence)
                if value in self.profile["components"]
            ),
            None,
        )
        if first is None:
            raise ValueError(
                "Configured link sequence contains no selected SDK archive"
            )
        merged = {}
        for item in self.ordinary:
            if item["path"] in merged:
                merged[item["path"]]["alwayslink"] |= item["alwayslink"]
            else:
                merged[item["path"]] = dict(item)
        ordinary = []
        for item in merged.values():
            ordinary += (
                ["-Wl,--push-state,--whole-archive"] if item["alwayslink"] else []
            )
            ordinary.append(item["path"])
            ordinary += ["-Wl,--pop-state"] if item["alwayslink"] else []
        application = (
            [self.archives[key] for key in reversed(self.local)]
            + self.index["linkopts"]
            + ordinary
        )
        if application:
            sequence[first:first] = [
                "-Wl,--start-group",
                *application,
                "-Wl,--end-group",
            ]
        return sequence

    def _produce(self, recipe, source, output):
        if recipe["type"] == "preprocess":
            tools._esp_idf_preprocess(
                dict(
                    compiler=self.spec["compiler"],
                    includes=[self.roots["$GEN"] + "/config"]
                    + [
                        esp_idf_expand(value, self.roots)
                        for value in recipe["includes"]
                    ],
                    source=source,
                    output=str(output),
                )
            )
        elif recipe["type"] == "ldgen":
            libraries = [
                self.archives[key]
                if key in self.archives
                else esp_idf_expand(key, self.roots)
                for key in self.profile["ldgen_libraries"]
                if key in self.archives
                or esp_idf_owner(key, self.profile) in self.selected
            ]
            libraries += [self.archives[key] for key in self.local] + [
                item["path"] for item in self.ordinary
            ]
            tools._esp_idf_linker(
                dict(
                    script=esp_idf_expand(self.profile["ldgen"]["script"], self.roots),
                    config=self.roots["$GEN"] + "/sdkconfig",
                    env=self.roots["$GEN"] + "/config.env",
                    sdk=self.roots["$IDF"],
                    template=source,
                    fragments=[
                        esp_idf_expand(value, self.roots)
                        for value in self.profile["fragments"]
                        if not esp_idf_owner(value, self.profile)
                        or esp_idf_owner(value, self.profile) in self.selected
                    ],
                    libraries=libraries,
                    objdump=esp_idf_driver(self.spec["compiler"], "objdump"),
                    output=str(output),
                )
            )
        else:
            raise ValueError("Unsupported linker producer: " + recipe["type"])

    def _generate(self, work):
        generated, pending = {}, dict(self.profile["linker"])
        while pending:
            before = len(pending)
            for logical, recipe in list(pending.items()):
                if recipe["source"] in pending:
                    continue
                output = work / recipe["output"]
                output.parent.mkdir(parents=True, exist_ok=True)
                source = generated.get(
                    recipe["source"], esp_idf_expand(recipe["source"], self.roots)
                )
                if (
                    recipe["source"].startswith("$GEN/")
                    and recipe["source"] not in generated
                ):
                    raise ValueError(
                        "Linker source has no supported producer: " + recipe["source"]
                    )
                self._produce(recipe, source, output)
                generated[logical] = str(output)
                pending.pop(logical)
            if len(pending) == before:
                raise ValueError("Cyclic linker generator recipes")
        return generated

    def run(self):
        sequence = self._sequence()
        with tempfile.TemporaryDirectory(prefix="esp-idf-link-") as temporary:
            generated = self._generate(Path(temporary))
            arguments = [
                self.archives.get(
                    value, generated.get(value, esp_idf_expand(value, self.roots))
                )
                for value in sequence
            ]
            Path(self.spec["elf"]).parent.mkdir(parents=True, exist_ok=True)
            esp_idf_run(
                [
                    esp_idf_driver(self.spec["compiler"], "g++"),
                    *arguments,
                    "-Wl,--Map=" + self.spec["map"],
                    "-o",
                    self.spec["elf"],
                ]
            )


def esp_idf_link_action(spec):
    EspIdfLinkSession(spec).run()


def esp_idf_artifact_action(spec):
    os.environ.update(spec.get("tool_environment", {}))
    if spec.get("recipe"):
        recipe = json.loads(Path(spec["recipe"]).read_text())
        if recipe.get("schema") != 1:
            raise ValueError("Unsupported image conversion recipe")
        arguments = recipe["arguments"]
    else:
        model, profile, roots = esp_idf_load_model(spec)
        arguments = profile["image"]["arguments"]
    operation = spec["operation"]
    if operation == "image":
        tools._esp_idf_image(
            dict(
                elf=spec["elf"],
                output=spec["output"],
                arguments=arguments,
            )
        )
    else:
        raise ValueError("Unknown image artifact operation: " + operation)
