"""BUILD-owned CMake configuration and canonical model projection."""

import argparse
import importlib.metadata
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if __package__:
    from .build_system import esp_idf_artifact_recipes, esp_idf_build_system
    from .cmake import (
        EspIdfCmakeSnapshot,
        esp_idf_catalog_profile,
        esp_idf_extract,
        esp_idf_harness,
        esp_idf_link_option_owners,
    )
    from .common import ESP_IDF_CMAKE_CAPABILITIES, EspIdfDiagnostics, esp_idf_digest
    from .host_tools import esp_idf_clean_environment
    from .inputs import esp_idf_action_inputs
    from .model import (
        esp_idf_canonical_contexts,
        esp_idf_model_source,
        esp_idf_native_toolchain_options,
        esp_idf_pack,
        esp_idf_sdk_closure,
        esp_idf_validate_model,
        esp_idf_validate_target_defaults,
        esp_idf_write_model,
    )
    from .ninja import EspIdfPaths, esp_idf_sdk_owner
    from .producers import esp_idf_digest_metadata_sentinel, esp_idf_verification_binding
    from .tee import esp_idf_prepare_tee, esp_idf_tee_service_roots, esp_idf_tee_snapshot
    from .rendering import EspIdfTemplates
    from .managed_components import esp_idf_configure
else:  # Direct repository-tool invocation.
    from build_system import esp_idf_artifact_recipes, esp_idf_build_system
    from cmake import (
        EspIdfCmakeSnapshot,
        esp_idf_catalog_profile,
        esp_idf_extract,
        esp_idf_harness,
        esp_idf_link_option_owners,
    )
    from common import ESP_IDF_CMAKE_CAPABILITIES, EspIdfDiagnostics, esp_idf_digest
    from host_tools import esp_idf_clean_environment
    from inputs import esp_idf_action_inputs
    from model import (
        esp_idf_canonical_contexts,
        esp_idf_model_source,
        esp_idf_native_toolchain_options,
        esp_idf_pack,
        esp_idf_sdk_closure,
        esp_idf_validate_model,
        esp_idf_validate_target_defaults,
        esp_idf_write_model,
    )
    from ninja import EspIdfPaths, esp_idf_sdk_owner
    from producers import esp_idf_digest_metadata_sentinel, esp_idf_verification_binding
    from tee import esp_idf_prepare_tee, esp_idf_tee_service_roots, esp_idf_tee_snapshot
    from rendering import EspIdfTemplates
    from managed_components import esp_idf_configure


if __package__:
    from .harness import esp_idf_cmake_input_token, esp_idf_kconfig_directories
else:
    from harness import esp_idf_cmake_input_token, esp_idf_kconfig_directories


def esp_idf_project_metadata(config, imported, metadata=None):
    """Bind actual imported metadata, or explicit metadata for a native harness."""
    if not imported:
        return {key: config[key] for key in ("project_name", "project_version")}
    if not isinstance(metadata, dict) or any(
        not isinstance(metadata.get(key), str) or not metadata[key] or "\0" in metadata[key]
        for key in ("project_name", "project_version")
    ):
        raise ValueError("Imported project did not provide valid native project metadata")
    return {key: metadata[key] for key in ("project_name", "project_version")}


class EspIdfImportSession:
    """Own scratch configuration, completed snapshots and model publication."""

    def __init__(self, args):
        self.args = args

    def requirements(self):
        from packaging.requirements import Requirement

        # Preserve the existing pinned-line selection and exact version comparison.
        # Requirement parses an expression, never pip hash/include directives.
        for name, version in re.findall(
            r"^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?==([^\s;\\]+)",
            self.args.requirements.read_text(),
            re.M,
        ):
            requirement = Requirement(name + "==" + version)
            if importlib.metadata.version(requirement.name) != version:
                raise ValueError(
                    "Python environment differs from requirements lock: " + name
                )

    def prepare(self):
        self.templates = EspIdfTemplates()
        self.diagnostics = (
            getattr(self.args, "diagnostics", None) or EspIdfDiagnostics()
        )
        self.requirements()
        self.components = {
            name: Path(path).absolute() for name, path in self.args.component
        }
        self.roots = {"$IDF": self.args.sdk.absolute()}
        self.owners = {}
        for name, root in self.components.items():
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.+-]*", name):
                raise ValueError("Invalid component registration name: " + name)
            token = "$COMPONENT_" + name
            self.roots[token] = root
            self.owners[token] = name
        managed_input = getattr(self.args, "managed_components", None)
        self.managed = (
            managed_input
            if isinstance(managed_input, dict)
            else (
                json.loads(managed_input.read_text())
                if managed_input
                else {"profiles": {}, "roots": {}}
            )
        )
        self.roots.update(
            {token: Path(path) for token, path in self.managed["roots"].items()}
        )
        self.legacy_components = dict(self.components)
        self.legacy_owners = dict(self.owners)
        self.backend = esp_idf_build_system(self.roots["$IDF"], self.args.build_system)
        print("ESP-IDF build system:", self.backend.name, flush=True)
        self.configurations = (
            self.args.configurations
            if isinstance(self.args.configurations, dict)
            else json.loads(self.args.configurations.read_text())
        )
        if not self.configurations:
            raise ValueError("At least one config is required")
        self.ordered = sorted(self.configurations)
        for name in self.ordered:
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", name):
                raise ValueError("Invalid profile name: " + name)
        self.defaults = {
            name: [Path(path) for path in config["defaults_paths"]]
            for name, config in self.configurations.items()
        }
        esp_idf_validate_target_defaults(self.args.chip, self.defaults)
        self.default_labels = {
            name: config["defaults"] for name, config in self.configurations.items()
        }
        self.work = (
            self.args.work_dir.absolute()
            if self.args.work_dir
            else Path(tempfile.mkdtemp(prefix="esp-idf-import-"))
        )
        self.work.mkdir(parents=True, exist_ok=True)
        if any(self.work.iterdir()):
            raise ValueError("Import work directory must be empty: " + str(self.work))

    def environment(self):
        self.compiler_dir = self.args.compiler.absolute().parent
        self.env = esp_idf_clean_environment(
            self.work / "home",
            [
                self.compiler_dir,
                self.args.cmake.absolute().parent,
                self.args.ninja.absolute().parent,
            ],
        )
        self.env.update(
            {
                "PYTHONDONTWRITEBYTECODE": "1",
                "IDF_PATH": str(self.roots["$IDF"]),
                "IDF_COMPONENT_MANAGER": "0",
                "IDF_TOOLS_PATH": str(self.work / "idf-tools"),
                "PYTHON": sys.executable,
                "PYTHONPATH": os.pathsep.join(sys.path),
                "PYTHONHASHSEED": "0",
                "SOURCE_DATE_EPOCH": "0",
            }
        )
        self.env.update(getattr(self.args, "tool_environment", {}))
        # SDK configuration interprets declared sources; it never repairs them.
        self.env.update(
            IDF_COMPONENT_MANAGER="0",
            IDF_COMPONENT_CHECK_NEW_VERSION="0",
            IDF_SKIP_CHECK_SUBMODULES="1",
        )

    def prepare_profile(self, name):
        self.components = dict(self.legacy_components)
        self.owners = dict(self.legacy_owners)
        for component, item in (
            self.managed["profiles"].get(name, {}).get("source_roots", {}).items()
        ):
            if component in self.components and self.components[component] != Path(
                item["path"]
            ):
                raise ValueError("Conflicting manual/managed component: " + component)
            self.components[component] = Path(item["path"])
            self.owners[item["token"]] = component
        print("Configuring metadata:", name, flush=True)
        self.config = self.configurations[name]
        self.profile_name = name
        self.roots["$PROJECT"] = self.work / ("project-" + name)
        self.kconfig_paths = [Path(path) for path in self.config["kconfig_root_paths"]]
        self.component_view = esp_idf_harness(
            self.roots["$PROJECT"],
            self.roots,
            self.components,
            self.kconfig_paths,
            self.config.get("cmake_inputs", {}),
            self.backend,
            bool(self.config.get("project")),
            self.config.get("kconfig_root_roles"),
            tee=bool(self.config.get("tee")),
        )
        edges = self.managed["profiles"].get(name, {}).get("source_requirements", {})
        edge_file = self.roots["$PROJECT"] / "manifest-edges.json"
        edge_file.write_text(json.dumps(edges, sort_keys=True))
        self.env["ESP_IDF_MANIFEST_EDGES"] = str(edge_file)
        self.build = self.work / name
        # Each configuration needs its own response-file directory. Recent
        # SDKs esp_idf_locate mutable cflags/ldflags beside the toolchain wrapper.
        self.toolchain = (
            self.build / "toolchain" / ("toolchain-" + self.args.chip + ".cmake")
        )
        self.toolchain.parent.mkdir(parents=True, exist_ok=True)
        self.toolchain.write_text(
            self.templates.render("cmake/toolchain.cmake.j2", chip=self.args.chip)
        )
        (self.build / ".cmake/api/v1/query").mkdir(parents=True)
        (self.build / ".cmake/api/v1/query/codemodel-v2").touch()
        self.project = self.config.get("project")
        self.source = (
            Path(self.project["root"]).absolute()
            if self.project
            else self.roots["$PROJECT"]
        )
        if self.project:
            self.roots["$PROJECT_IMPORT"] = self.source
            self.prepare_import_configuration()
        self.signing_stub = None
        if self.config.get("signing"):
            # CMake's native bootloader checks existence, never key contents.
            # Project only that declared fact into scratch. Productive security
            # operations receive the actual File exclusively through BUILD.
            self.signing_stub = self.work / ("signing-" + name) / self.config["signing"]["logical_name"]
            self.signing_stub.parent.mkdir(parents=True, exist_ok=True)
            self.signing_stub.touch()
        self.digest_stub = None
        if self.project:
            resolved = json.loads((self.build / "config/sdkconfig.json").read_text())
            self.digest_stub = esp_idf_digest_metadata_sentinel(resolved, self.config.get("signing"), self.build)
        self.cmd_tee = []
        esp_idf_prepare_tee(self)

    def prepare_import_configuration(self):
        """Seed an imported project's SDKCONFIG solely from its own declared inputs."""
        roles = self.config["kconfig_root_roles"]
        paths = self.config["kconfig_root_paths"]
        outputs = {
            kind: str(self.build / path)
            for kind, path in (
                ("config", "sdkconfig"),
                ("header", "config/sdkconfig.h"),
                ("cmake", "config/sdkconfig.cmake"),
                ("json", "config/sdkconfig.json"),
            )
        }
        version = self.roots["$IDF"] / "version.txt"
        esp_idf_configure(dict(
            sdk=str(self.roots["$IDF"]),
            chip=self.args.chip,
            version=version.read_text().strip() if version.is_file() else "",
            work=str(self.build),
            build_system=self.backend.name,
            component_roots=[str(path) for path in self.components.values()],
            defaults=[str(path) for path in self.defaults[self.profile_name]],
            kconfigs=[path for path, role in zip(paths, roles) if role == "component"],
            project_kconfigs=[path for path, role in zip(paths, roles) if role == "project"],
            outputs=outputs,
        ))

    def command(self, name):
        self.cmd = [
            str(self.args.cmake.absolute()),
            "-S",
            str(self.source),
            "-B",
            str(self.build),
            "-GNinja",
            "-DCMAKE_MAKE_PROGRAM=" + str(self.args.ninja.absolute()),
            "-DPYTHON=" + sys.executable,
            "-DPYTHON_DEPS_CHECKED=1",
            "-DCMAKE_DISABLE_FIND_PACKAGE_Git=TRUE",
            "-DIDF_TARGET=" + self.args.chip,
            "-DIDF_BUILD_V2=" + ("1" if self.backend.name == "v2" else "0"),
            "-DIDF_PATH=" + str(self.roots["$IDF"]),
            "-DCMAKE_TOOLCHAIN_FILE=" + str(self.toolchain),
            "-DCMAKE_C_COMPILER=" + str(self.args.compiler.absolute()),
            "-DCMAKE_CXX_COMPILER="
            + str(self.compiler_dir / self.args.compiler.name.replace("gcc", "g++")),
            "-DCMAKE_C_COMPILER_WORKS=TRUE",
            "-DCMAKE_CXX_COMPILER_WORKS=TRUE",
            "-DCMAKE_C_COMPILER_ABI=ELF",
            "-DCMAKE_CXX_COMPILER_ABI=ELF",
            "-DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY",
            "-DSDKCONFIG_DEFAULTS=" + ";".join(str(p) for p in self.defaults[name]),
            "-DSDKCONFIG=" + str(self.build / "sdkconfig"),
        ]
        compiler_version = subprocess.check_output(
            [str(self.args.compiler.absolute()), "-dumpversion"], text=True
        ).strip()
        for language in ("C", "CXX", "ASM"):
            self.cmd += [
                "-DCMAKE_" + language + "_COMPILER_ID_RUN=TRUE",
                "-DCMAKE_" + language + "_COMPILER_ID=GNU",
                "-DCMAKE_" + language + "_COMPILER_VERSION=" + compiler_version,
                "-DCMAKE_" + language + "_COMPILER_FORCED=TRUE",
            ]
        self.cmd += [
            "-DCMAKE_COMPILER_IS_GNUCC=TRUE",
            "-DCMAKE_COMPILER_IS_GNUCXX=TRUE",
            # Metadata harness baseline (GNU17/C++17), not a claim about a new
            # compiler default. SDK CMake supplies actual selected -std options,
            # captured from the File API; no CMake target execution is permitted.
            "-DCMAKE_C_STANDARD_COMPUTED_DEFAULT=17",
            "-DCMAKE_CXX_STANDARD_COMPUTED_DEFAULT=17",
            "-DCMAKE_C_EXTENSIONS_COMPUTED_DEFAULT=ON",
            "-DCMAKE_CXX_EXTENSIONS_COMPUTED_DEFAULT=ON",
        ]
        self.cmd += [
            "-D" + key + "=" + value
            for key, value in ESP_IDF_CMAKE_CAPABILITIES.items()
        ]
        if self.project:
            self.cmd += [
                "-DPROJECT_SOURCE_DIR=" + str(self.roots["$PROJECT"]),
                "-DCMAKE_PROJECT_INCLUDE="
                + str(self.roots["$PROJECT"] / "project-hook.cmake"),
            ]
        self.cmd += self.cmd_tee
        if self.signing_stub:
            self.cmd.append("-DSECURE_BOOT_SIGNING_KEY=" + str(self.signing_stub))
            if self.config["signing"].get("public_key"):
                # Origin: bootloader_support's manual V1 verification branch
                # inherits this CMake variable from the native parent project.
                # Rationale: an independent bootloader receives the same declared
                # public File without a parent build or private Configure input.
                self.cmd.append("-DSECURE_BOOT_VERIFICATION_KEY=" + self.config["signing"]["public_key"])

    def configure_profile(self, name):
        self.log = self.build / "configure.log"
        seen_configurations = set()
        # Module convergence budget: at most eight CMake requirement rounds;
        # repeated signatures fail separately instead of accepting stale metadata.
        for attempt in range(8):
            with self.log.open("w") as output:
                result = self.diagnostics.call(
                    "cmake",
                    subprocess.run,
                    self.cmd,
                    env=self.env,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                )
            if not self.backend.reconfigure(self.build):
                break
            resolved = esp_idf_digest(
                json.loads((self.build / "config/sdkconfig.json").read_text())
            )
            if resolved in seen_configurations:
                raise ValueError("Cyclic manifest/Kconfig configuration: " + name)
            seen_configurations.add(resolved)
            print(
                "Reconfiguring resolved manifest conditions:",
                name,
                attempt + 1,
                flush=True,
            )
        else:
            raise ValueError("Manifest/Kconfig configuration did not converge: " + name)
        if self.digest_stub:
            self.digest_stub.unlink(missing_ok=True)
        if result.returncode:
            self.diagnostics = self.log.read_text()
            errors = re.findall(r"CMake Error.*?(?=\n\n|\Z)", self.diagnostics, re.S)
            raise ValueError(
                f"CMake configuration failed (exit {result.returncode}); see {self.log}\n"
                + "\n\n".join(errors)
                + "\n"
                # Bound error output to its final 1000 characters.
                + self.diagnostics[-1000:]
            )

    def read_snapshot(self):
        aliases = {
            token: self.component_view / owner
            for token, owner in self.owners.items()
        }
        runtime_roots = dict(self.roots, **{"$GEN": self.build, "$PYTHON": Path(sys.executable), "$CMAKE": self.args.cmake.absolute()})
        if self.config.get("signing"):
            runtime_roots["$SIGNING_KEY"] = self.signing_stub
            aliases["$SIGNING_KEY"] = self.source / self.config["signing"]["logical_name"]
            if self.config["signing"].get("public_key"):
                runtime_roots["$SIGNING_PUBLIC"] = Path(self.config["signing"]["public_key"])
        for source, relative in sorted(self.config.get("cmake_inputs", {}).items()):
            token = esp_idf_cmake_input_token(relative)
            runtime_roots[token] = Path(source)
            aliases[token] = self.roots["$PROJECT"] / relative
        for index, parent in enumerate(esp_idf_kconfig_directories(self.kconfig_paths, self.config.get("kconfig_directories", []))):
            token = "$KCONFIG_" + str(index)
            runtime_roots[token] = parent
        parent_tokens = {parent: "$KCONFIG_" + str(index) for index, parent in enumerate(esp_idf_kconfig_directories(self.kconfig_paths, self.config.get("kconfig_directories", [])))}
        roles = self.config.get("kconfig_root_roles", ["component" if path.name == "Kconfig" else "project" for path in self.kconfig_paths])
        for index, path in enumerate(self.kconfig_paths):
            filename = "Kconfig" if roles[index] == "component" else "Kconfig.projbuild"
            aliases[parent_tokens[path.parent] + "/" + path.name] = self.component_view / ("project_kconfig_" + str(index)) / filename
        self.paths = EspIdfPaths(runtime_roots, aliases, self.owners)
        esp_idf_tee_snapshot(self)
        self.paths.signing_version = self.config.get("signing", {}).get("version")
        self.description = json.loads(
            (self.build / "project_description.json").read_text()
        )
        if hasattr(self.backend, "description"):
            self.description = self.backend.description(self.build, self.description)
        for component, info in self.description["build_component_info"].items():
            directory = self.paths.normalize(info["dir"])
            if esp_idf_sdk_owner(directory, self.paths.owners) or directory.startswith(
                "$PROJECT_IMPORT/"
            ):
                self.paths.owners[directory] = component
        self.snapshot = self.diagnostics.call(
            "file_api_ninja", EspIdfCmakeSnapshot, self.build
        )

    def project_profile(self, name):
        self.profiles[name] = esp_idf_extract(
            self.build,
            self.paths,
            self.snapshot,
            self.project.get("cmake_target", "") if self.project else "",
        )
        if getattr(self.paths, "configure_files", None):
            self.profiles[name]["configure_files"] = self.paths.configure_files
        if getattr(self.paths, "tee", None):
            self.profiles[name]["tee"] = self.paths.tee
        self.backend.profile(self.profiles[name])
        self.profiles[name] = esp_idf_catalog_profile(
            self.build,
            self.profiles[name],
            self.paths,
            self.backend,
            synthetic=not self.project,
            default_components=self.managed["profiles"]
            .get(name, {})
            .get("source_roots", {}),
            snapshot=self.snapshot,
            description=self.description,
        )
        esp_idf_tee_service_roots(self.profiles[name], self.config.get("tee"))
        self.profiles[name]["common_closure"] = esp_idf_sdk_closure(
            self.profiles[name], []
        )
        self.profiles[name]["default_closure"] = esp_idf_sdk_closure(
            self.profiles[name], self.profiles[name]["default_roots"]
        )
        for node_name, node in self.profiles[name]["sdk_components"].items():
            node["closure"] = esp_idf_sdk_closure(self.profiles[name], [node_name])
        esp_idf_link_option_owners(self.build, self.profiles[name], self.paths)
        scopes = self.diagnostics.call(
            "input_scopes",
            esp_idf_action_inputs,
            self.build,
            self.profiles[name],
            self.paths,
            self.snapshot,
            getattr(self.args, "declared_files", None),
        )
        if hasattr(self.args, "textual_inputs"):
            self.args.textual_inputs.update(scopes.textual_snapshot())
        image_recipe, size_policy = esp_idf_artifact_recipes(
            self.build,
            self.snapshot,
            self.project.get("cmake_target", "") if self.project else "",
            ram_application=(
                self.profiles[name]["config_values"].get("APP_BUILD_TYPE_RAM") is True
            ),
            tee_partition_table=self.config.get("tee", {}).get("partition_table"),
            signing_version=self.config.get("signing", {}).get("version"),
            signing_keys=[self.signing_stub, self.source / self.config["signing"]["logical_name"]] if self.config.get("signing") else (),
            manual_digest_key=self.digest_stub,
        )
        self.profiles[name]["image"] = image_recipe
        self.profiles[name]["size_policy"] = size_policy
        esp_idf_verification_binding(self.profiles[name]["config_values"], self.config.get("signing"), self.config.get("cmake_inputs", {}), size_policy)
        if self.paths.specs:
            self.profiles[name]["specs"] = dict(self.paths.specs)
        manifest_data = self.managed["profiles"].get(name, {}).get("manifests", {})
        if manifest_data:
            self.profiles[name]["manifests"] = {
                label: {
                    key: value
                    for key, value in info.items()
                    if key not in ("path", "conditions")
                }
                for label, info in manifest_data.items()
            }
        self.profiles[name]["resolved_components"] = self.managed["profiles"].get(name, {}).get("resolved_components", {})
        self.profiles[name]["resolved_sources"] = (
            self.managed["profiles"].get(name, {}).get("resolved_sources", {})
        )
        metadata = json.loads((self.build / "sdk-project-metadata.json").read_text()) if self.project else None
        self.profiles[name].update(esp_idf_project_metadata(self.config, bool(self.project), metadata))
        self.profiles[name].update(
            defaults=self.default_labels[name],
            project_directory=self.config["project_directory"],
            kconfig_root_labels=self.config["kconfigs"] + self.config["project_kconfigs"],
            project_scope=self.config.get("project_scope", ""),
        )

    def publish(self):
        self.args.configured_directories = {name: self.work / name for name in self.profiles}
        lock = esp_idf_pack(self.profiles)
        lock["source_roots"] = dict(self.args.source_root)
        esp_idf_canonical_contexts(lock)
        destination = self.args.output
        esp_idf_validate_model(lock)
        encoded = esp_idf_model_source(lock)
        if self.args.check:
            if (
                not destination.exists()
                or destination.read_text(encoding="utf-8") != encoded
            ):
                raise ValueError(
                    "Generated build metadata differs from the comparison file"
                )
        elif destination is not None:
            esp_idf_write_model(destination, lock)
            if self.args.repository:
                print(
                    "ESP_IDF_IMPORT_RESULT="
                    + json.dumps(
                        dict(
                            model=lock,
                            native_toolchains=esp_idf_native_toolchain_options(lock),
                            build_system=self.backend.name,
                        ),
                        sort_keys=True,
                    ),
                    flush=True,
                )
        if destination is not None:
            print("Build model:", destination, flush=True)
        return lock

    def run(self):
        self.prepare()
        succeeded = False
        try:
            self.environment()
            self.profiles = {}
            for name in self.ordered:
                self.prepare_profile(name)
                self.command(name)
                self.configure_profile(name)
                self.read_snapshot()
                self.project_profile(name)
            lock = self.publish()
            succeeded = True
            return lock
        finally:
            if not self.args.work_dir and succeeded:
                shutil.rmtree(self.work)
            elif not succeeded:
                print("Metadata workspace retained:", self.work, file=sys.stderr)


def esp_idf_refresh(args):
    return EspIdfImportSession(args).run()


def esp_idf_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo", type=Path, default=Path(__file__).resolve().parents[2]
    )
    for name in ("sdk", "compiler", "cmake", "ninja", "requirements"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument(
        "--repository",
        action="store_true",
        help="also generate SDK component BUILD targets",
    )
    parser.add_argument("--chip", required=True)
    parser.add_argument("--build-system", choices=("v1", "v2"), required=True)
    parser.add_argument("--configurations", type=Path, required=True)
    parser.add_argument("--tool-environment", type=json.loads, default={})
    parser.add_argument("--managed-components", type=Path)
    parser.add_argument(
        "--component", nargs=2, action="append", default=[], metavar=("NAME", "PATH")
    )
    parser.add_argument(
        "--source-root",
        nargs=2,
        action="append",
        default=[],
        metavar=("TOKEN", "LABEL_PREFIX"),
    )
    parser.add_argument("--rules-label")
    parser.add_argument("--compatible", action="append", default=[])
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="generated Starlark module exporting ESP_IDF_MODEL",
    )
    parser.add_argument(
        "--work-dir", type=Path, help="empty directory retained for metadata inspection"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="configure and compare without replacing the lock",
    )
    args = parser.parse_args()
    try:
        esp_idf_refresh(args)
    except (
        ValueError,
        KeyError,
        OSError,
        subprocess.CalledProcessError,
        importlib.metadata.PackageNotFoundError,
    ) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    esp_idf_main()
