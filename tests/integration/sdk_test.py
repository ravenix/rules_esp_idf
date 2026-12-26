"""Explicit real-SDK graph and execution probes, selectable through bazel test."""
from contextlib import nullcontext
import argparse
import json
import hashlib
import subprocess
import os
from pathlib import Path
import re
import shutil
import signal
import struct
import sys
import tempfile
from unittest.mock import patch

from tests.support import cache_check, execution_cache, execution_check, image_cache, multi_chip_check, multi_sdk_check, release_check
from tests.support.paths import esp_idf_bazel, esp_idf_materialize_rules
from tests.support.network import esp_idf_network_listener, esp_idf_network_probe


def esp_idf_preserve_evidence(root, probe):
    """Retain bounded reports, not SDK extractions, output bases or aquery dumps."""
    output = os.environ.get("TEST_UNDECLARED_OUTPUTS_DIR")
    if not output:
        return
    for name, directory in (("execution", root), ("image", root / "reports"), ("consumer", root / "consumer")):
        if not directory.is_dir():
            continue
        for source in directory.iterdir():
            if not source.is_file() or not (source.name == "report.json" or source.suffix in (".compact", ".log")
                                           or source.name.endswith((".json.gz", ".profile.gz"))):
                continue
            destination = Path(output) / probe / name / source.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)


def _esp_idf_smoke_command(command, workspace, log):
    """Allow a cold SDK build and cancel its server command before cleanup."""
    with subprocess.Popen(command, cwd=workspace, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
        try:
            stdout, stderr = process.communicate(timeout=3600)
        except subprocess.TimeoutExpired as error:
            process.send_signal(signal.SIGINT if os.name != "nt" else signal.SIGTERM)
            try:
                stdout, stderr = process.communicate(timeout=60)
            except subprocess.TimeoutExpired:
                process.kill()
                stdout, stderr = process.communicate(timeout=60)
            log.write_text(stdout + stderr)
            raise RuntimeError("SDK smoke command exceeded 3600s; see " + str(log)) from error
    log.write_text(stdout + stderr)
    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def esp_idf_smoke(root, options, listener=None):
    """One build initializes a fresh consumer and exercises both native roles."""
    from tests.support.image_fixture import esp_idf_prepare_image
    workspace = root / "consumer"
    esp_idf_prepare_image(workspace, rules=root / "rules", version=options.version, chip=options.chip,
                             build_system=options.build_system, manifest_probe=options.manifest_probe,
                             bootloader_build_system=options.bootloader_build_system)
    command = [esp_idf_bazel(), "--nohome_rc", "--nosystem_rc", "--output_base=" + str(root / "output")]
    cache_options = ["--repository_cache=" + options.repository_cache] if options.repository_cache else []
    if options.reuse_archives_from:
        # Reuse immutable tool extractions only. SDK sources, metadata, Python resolution,
        # configuration and action state still belong to this isolated consumer.
        external = Path(options.reuse_archives_from).resolve() / "external"
        for directory in sorted(external.iterdir()):
            archive = directory.name.startswith("rules_esp_idf++esp_idf+esp_dist_")
            if directory.is_dir() and archive:
                cache_options.append("--override_repository=" + directory.name + "=" + str(directory))
    if listener:
        cache_options += ["--spawn_strategy=linux-sandbox", "--sandbox_default_allow_network=true"]
        component = workspace / "app/catalog_probe"
        (component / "network_probe.py").write_text(esp_idf_network_probe(listener.endpoint))
        project = component / "CMakeLists.txt"
        original_project = project.read_text()
        download_probe = ('\nfile(DOWNLOAD "' + listener.url + '" "${CMAKE_CURRENT_BINARY_DIR}/network_probe.txt" TIMEOUT 1 STATUS network_status)\n'
            'list(GET network_status 0 network_result)\n'
            'if(network_result EQUAL 0)\n  message(FATAL_ERROR "ESP_IDF_NETWORK_POLICY_BYPASSED")\nendif()\n')
        child_probe = ('execute_process(COMMAND "$ENV{PYTHON}" "${CMAKE_CURRENT_LIST_DIR}/network_probe.py" RESULT_VARIABLE network_result)\n'
            'if(NOT network_result EQUAL 0)\n  message(FATAL_ERROR "ESP_IDF_NETWORK_POLICY_BYPASSED")\nendif()\n')
        project.write_text(original_project + download_probe + child_probe)
    targets = ["//app:minimal_package", "//app:custom_boot_image", "//app:all_sdk_image", "//app:bootloader_all_sdk_image"]
    report = {}
    try:
        for stage in ("first", "unchanged"):
            result = _esp_idf_smoke_command(command + ["build", *targets, "--jobs=4", "--noshow_progress", *cache_options],
                                            workspace, root / (stage + ".log"))
            if result.returncode:
                raise RuntimeError(result.stderr[-8000:])
            output = workspace / "bazel-bin/app"
            files = [path for path in (output / "minimal_package").rglob("*") if path.is_file()]
            for image in ("custom_boot_image", "all_sdk_image", "bootloader_all_sdk_image"):
                for suffix in (".bin", ".elf", ".map"):
                    path = output / (image + suffix)
                    assert path.is_file() and path.stat().st_size, path
                    files.append(path)
            hashes = {str(path.relative_to(workspace / "bazel-bin/app")): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
            assert any(name.endswith("minimal_package/minimal_checked.bin") for name in hashes)
            assert any(name.endswith("minimal_package/_bootloader.bin") for name in hashes)
            processes = execution_cache.esp_idf_process_counts(result.stderr)
            report[stage] = dict(output_sha256=hashes, processes=processes)
        for image, configuration in (("all_sdk_image", "all_sdk_image_config"), ("bootloader_all_sdk_image", "bootloader_all_sdk_image_config")):
            internal = next((workspace / "bazel-out").glob("*/bin/app/_esp_idf_internal/" + configuration))
            model = json.loads((internal / "model.json").read_text())["profiles"]["build"]
            index = json.loads(next((workspace / "bazel-out").glob("*/bin/app/_esp_idf_internal/" + image + "/archive_index.json")).read_text())
            for symbol in ("ESP_IDF_FIXTURE_COMPONENT_KCONFIG", "ESP_IDF_FIXTURE_SECOND_COMPONENT_KCONFIG", "ESP_IDF_FIXTURE_SECOND_PROJECT_KCONFIG"):
                assert model["config_values"][symbol] is True, (image, symbol)
            expected = {name for name, node in model["sdk_components"].items() if node["root"].startswith("$IDF/")}
            assert expected <= set(index["selected"]), (image, expected - set(index["selected"]))
            assert "unselected_probe" not in index["selected"]
        report["sdk_aggregate"] = dict(application=True, restricted_bootloader=True, unselected_import_excluded=True)
        assert report["first"]["output_sha256"] == report["unchanged"]["output_sha256"]
        assert not any(kind in report["unchanged"]["processes"] for kind in ("linux-sandbox", "processwrapper-sandbox", "local")), "Unchanged build executed native actions"
        result = subprocess.run(command + ["cquery", "set(//app:factory_package //app:ota_package)", "--noshow_progress", *cache_options],
                                cwd=workspace, capture_output=True, text=True, timeout=180)
        (root / "analysis.log").write_text(result.stdout + result.stderr)
        if result.returncode:
            raise RuntimeError(result.stderr[-8000:])
        if listener:
            assert len(listener.connections) == 1, "Productive SDK actions reached the network listener"
            for kind in ("download", "child"):
                if kind == "child":
                    project.write_text(original_project + child_probe)
                control = _esp_idf_smoke_command(command + ["build", *targets, "--jobs=4", *cache_options,
                    "--disk_cache=", "--modify_execution_info=EspIdfConfigure=-block-network"],
                    workspace, root / ("network-" + kind + "-control.log"))
                assert control.returncode and "ESP_IDF_NETWORK_POLICY_BYPASSED" in control.stderr, control.stderr[-8000:]
            assert len(listener.connections) >= 3, "SDK CMake network controls did not reach their listener"
            report["network"] = dict(isolation="linux-sandbox", productive_connections=0, download_control=True, child_control=True)
        (root / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        print(json.dumps(report, indent=2, sort_keys=True))
    finally:
        subprocess.run(command + ["shutdown"], cwd=workspace, capture_output=True, timeout=60)


def esp_idf_configuration_probe(root, options):
    """Execute all bound tables and Kconfig roles without image compilation."""
    from tests.support.image_fixture import esp_idf_prepare_image
    workspace = root / "consumer"
    esp_idf_prepare_image(workspace, rules=root / "rules", **{name: getattr(options, name) for name in (
        "version", "chip", "build_system", "bootloader_build_system", "manifest_probe", "legacy_drivers")})
    # A fresh configuration binds the native SDK table without additional inputs.
    (workspace / "app/sdkconfig.standard").write_text("CONFIG_PARTITION_TABLE_CUSTOM=n\nCONFIG_PARTITION_TABLE_SINGLE_APP=y\n")
    build = workspace / "app/BUILD.bazel"
    build.write_text(build.read_text() + f'''
esp_idf_project(project_version="1", name="standard_project", project_name="fixture", deps=[":main"])
esp_idf_config(name="standard", sdk="@esp_idf_build//:sdk", build_system="{options.build_system or 'v2'}", project=":standard_project", defaults=["sdkconfig.standard", "sdkconfig.factory"])
esp_idf_image(name="standard_image",config=":standard",chip="{options.chip or 'esp32c5'}")


esp_idf_config(name="standard_bootloader", sdk="@esp_idf_build//:sdk", build_system="{options.bootloader_build_system or options.build_system or 'v2'}", project="@esp_idf_build//:bootloader", defaults=["sdkconfig.standard", "sdkconfig.factory"])
esp_idf_image(name="standard_bootloader_image",config=":standard_bootloader",chip="{options.chip or 'esp32c5'}")
esp_idf_partition(name="standard_bootloader_partition", image=":standard_bootloader_image", partition="bootloader", layout=":standard_image")
esp_idf_partition(name="native_probe_partition", src="native_probe_payload.bin", partition="storage", layout=":factory_image")
esp_idf_package(name="native_probe_package",partitions=[":native_probe_partition"])
''')
    (workspace / "app/native_probe_payload.bin").write_bytes(b"declared native publication fixture")
    original_csv = (workspace / "app/partitions.csv").read_bytes()
    command = [esp_idf_bazel(), "--nohome_rc", "--nosystem_rc", "--output_base=" + str(root / "output")]
    cache_options = ["--repository_cache=" + options.repository_cache] if options.repository_cache else []
    profile = root / "configuration.profile.gz"
    try:
        result = _esp_idf_smoke_command(command + ["build", "//app:factory_image", "//app:ota_image", "//app:_bootloader", "//app:standard_image", "//app:standard_bootloader_partition", "//app:custom_boot_partition",
            "--output_groups=esp_idf_layout_evidence", "--jobs=3", "--noshow_progress", "--profile=" + str(profile), *cache_options], workspace, root / "configuration.log")
        if result.returncode:
            raise RuntimeError(result.stderr[-8000:])
        tables, models = {}, {}
        table_owners = dict(factory="factory", ota="ota", standard="standard")
        for name, owner in table_owners.items():
            table_directory = next((workspace / "bazel-out").glob("*/bin/app/_esp_idf_internal/" + owner))
            tables[name] = json.loads((table_directory / "partition_table.json").read_text())
            assert tables[name]["binary_sha256"] == hashlib.sha256((table_directory.parent.parent / owner / "partition_table.bin").read_bytes()).hexdigest()
        for name in (*table_owners, "bootloader", "standard_bootloader", "custom_boot_image_config"):
            directory = next((workspace / "bazel-out").glob("*/bin/app/_esp_idf_internal/" + name))
            models[name] = json.loads((directory / "model.json").read_text())
            values = models[name]["profiles"]["build"]["config_values"]
            default_bootloader = name in ("bootloader", "standard_bootloader")
            for symbol in ("ESP_IDF_FIXTURE_COMPONENT_KCONFIG", "ESP_IDF_FIXTURE_SECOND_COMPONENT_KCONFIG",
                           "ESP_IDF_FIXTURE_SECOND_PROJECT_KCONFIG"):
                assert values.get(symbol) is (None if default_bootloader else True), (name, symbol)
            if not default_bootloader:
                assert values["ESP_IDF_FIXTURE_OPTIONAL"] == (name == "ota")
            else:
                assert not models[name].get("cmake_resources"), "Default bootloader acquired application resources"
                assert models[name]["profiles"]["build"]["project_name"] == "bootloader"
        for name, owner, selected in (("bootloader", "_bootloader", "factory"),
                                       ("standard_bootloader", "standard_bootloader_partition", "standard"),
                                       ("custom_boot_image_config", "custom_boot_partition", "factory")):
            directory = next((workspace / "bazel-out").glob("*/bin/app/_esp_idf_internal/" + owner))
            evidence = json.loads((directory / "layout_compatibility.json").read_text())
            model = next((workspace / "bazel-out").glob("*/bin/app/_esp_idf_internal/" + name + "/model.json"))
            selected_descriptor = next((workspace / "bazel-out").glob("*/bin/app/_esp_idf_internal/" + table_owners[selected] + "/partition_table.json"))
            assert evidence["schema"] == 1 and evidence["mode"] in ("native", "constraints")
            assert evidence["model_sha256"] == hashlib.sha256(model.read_bytes()).hexdigest()
            assert evidence["table_sha256"] == hashlib.sha256(selected_descriptor.read_bytes()).hexdigest()
            assert evidence["table_binary_sha256"] == tables[selected]["binary_sha256"]
            assert not (directory / "partition_table.json").exists(), "A layout check synthesized a table descriptor"
            assert not (directory.parent.parent / owner / "partition_table.bin").exists(), "A layout check copied the selected table"
            tables[name] = tables[selected]
        assert tables["factory"] == tables["ota"], "Contexts resolved incompatible tables"
        for name in ("standard", "standard_bootloader"):
            assert not models[name].get("cmake_resources"), "A standard SDK CSV acquired a project resource binding"
            assert tables[name]["source"].endswith("/components/partition_table/partitions_singleapp.csv")
            source = (workspace / "bazel-out").resolve().parent / tables[name]["source"]
            assert hashlib.sha256(source.read_bytes()).hexdigest() == tables[name]["partitions_sha256"]
        assert models["factory"]["build_system"] == (options.build_system or "v2")
        assert models["bootloader"]["build_system"] == (options.bootloader_build_system or options.build_system or "v2")
        assert (workspace / "app/partitions.csv").read_bytes() == original_csv
        executed = execution_cache.esp_idf_local_spawn_mnemonics(profile)
        native_profile = root / "native-publication.profile.gz"
        native = _esp_idf_smoke_command(command + ["build", "//app:native_probe_package",
            "--@rules_esp_idf//:chip=" + (options.chip or "esp32c5"), "--jobs=1", "--noshow_progress",
            "--profile=" + str(native_profile), *cache_options], workspace, root / "native-publication.log")
        if native.returncode:
            raise RuntimeError(native.stderr[-8000:])
        package = workspace / "bazel-bin/app/native_probe_package"
        manifest = json.loads((package / "flasher_args.json").read_text())
        slot = tables["factory"]["partitions"]["otadata"]
        binary = package / manifest["flash_files"][hex(slot["offset"])]
        assert binary.is_file() and binary.stat().st_size == slot["size"]
        for mnemonic, count in execution_cache.esp_idf_local_spawn_mnemonics(native_profile).items():
            executed[mnemonic] = executed.get(mnemonic, 0) + count
        assert not set(executed) & {"EspIdfCompile", "EspIdfArchive", "EspIdfLink", "EspIdfImage"}, executed
        report = dict(configuration_only=True, archive_cache_reused=bool(options.repository_cache), kconfig_roles_verified=True, relative_includes_verified=True, standard_sdk_csv_verified=True,
            application_build_system=models["factory"]["build_system"], bootloader_build_system=models["bootloader"]["build_system"],
            native_publication_verified=True, layout_compatibility_verified=True,
            executed_spawn_mnemonics=executed, table_binary_sha256=tables["factory"]["binary_sha256"])
        (root / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        print(json.dumps(report, indent=2, sort_keys=True))
    finally:
        subprocess.run(command + ["shutdown"], cwd=workspace, capture_output=True, timeout=60)


def esp_idf_project_probe(root, options):
    """Resolve native/imported metadata and cache declared CMake version changes."""
    from tests.support.image_fixture import esp_idf_prepare_image
    workspace = root / "consumer"
    esp_idf_prepare_image(workspace, rules=root / "rules", version=options.version, chip=options.chip,
                         build_system=options.build_system)
    application = workspace / "app/imported_metadata_project"
    (application / "main").mkdir(parents=True)
    entry = application / "CMakeLists.txt"
    original = '''cmake_minimum_required(VERSION 3.22)
set(COMPONENTS main)
set(PROJECT_VER "cmake-version-7")
include("${IDF_PATH}/tools/cmake/project.cmake")
project(imported_metadata)
'''
    if options.build_system != "v1":
        # Origin: the SDK v2 lifecycle used by the independent RAM fixture.
        # Rationale: metadata must come from the selected backend's actual
        # project entry, not a classic project interpreted with v2 properties.
        original = '''cmake_minimum_required(VERSION 3.22)
set(COMPONENTS main)
set(PROJECT_VER "cmake-version-7")
include($ENV{IDF_PATH}/tools/cmakev2/idf.cmake)
project(imported_metadata C CXX ASM)
idf_project_init()
idf_project_default()
'''
    entry.write_text(original)
    (application / "main/CMakeLists.txt").write_text('idf_component_register(SRCS "main.c")\n')
    (application / "main/main.c").write_text("void app_main(void) {}\n")
    (workspace / "app/sdkconfig.standard").write_text("CONFIG_PARTITION_TABLE_CUSTOM=n\nCONFIG_PARTITION_TABLE_SINGLE_APP=y\n")
    with (workspace / "app/BUILD.bazel").open("a") as build:
        build.write(f'''
esp_idf_project(name="native_metadata_project", project_name="native_metadata", project_version="2", deps=[":minimal"])
esp_idf_import_project(name="imported_metadata_project", cmake_lists="imported_metadata_project/CMakeLists.txt", srcs=glob(["imported_metadata_project/**"]))
esp_idf_config(name="native_metadata", sdk="@esp_idf_build//:sdk", project=":native_metadata_project", build_system="{options.build_system or 'v2'}", defaults=["sdkconfig.standard"])
esp_idf_config(name="imported_metadata", sdk="@esp_idf_build//:sdk", project=":imported_metadata_project", build_system="{options.build_system or 'v2'}", defaults=["sdkconfig.standard"])
esp_idf_image(name="native_metadata_image", config=":native_metadata", chip="{options.chip or 'esp32c5'}")
esp_idf_image(name="imported_metadata_image", config=":imported_metadata", chip="{options.chip or 'esp32c5'}")
''')
    command = [esp_idf_bazel(), "--nohome_rc", "--nosystem_rc", "--output_base=" + str(root / "output")]
    cache_options = ["--repository_cache=" + options.repository_cache] if options.repository_cache else []
    stages = {}

    def build_metadata(stage, version):
        profile = root / (stage + ".profile.gz")
        result = _esp_idf_smoke_command(command + ["build", "//app:native_metadata_image", "//app:imported_metadata_image",
            "--output_groups=esp_idf_layout_evidence", "--jobs=3", "--noshow_progress", "--noslim_profile",
            "--disk_cache=" + str(root / "disk_cache"), "--profile=" + str(profile),
            "--remote_download_regex=.*/app/_esp_idf_internal/(native_metadata|imported_metadata)/model[.]json",
            *cache_options], workspace, root / (stage + ".log"))
        if result.returncode:
            raise RuntimeError(result.stderr[-8000:])
        metadata = {}
        for name, expected in (("native_metadata", "2"), ("imported_metadata", version)):
            model = next((workspace / "bazel-out").glob("*/bin/app/_esp_idf_internal/" + name + "/model.json"))
            resolved = json.loads(model.read_text())["profiles"]["build"]
            metadata[name] = {key: resolved[key] for key in ("project_name", "project_version")}
            assert metadata[name] == dict(project_name=name, project_version=expected), metadata[name]
        executed = execution_cache.esp_idf_local_spawn_mnemonics(profile)
        assert not set(executed) & {"EspIdfCompile", "EspIdfArchive", "EspIdfLink", "EspIdfImage"}, executed
        stages[stage] = dict(metadata=metadata, executed_spawn_mnemonics=executed)
        (root / "report.json").write_text(json.dumps(dict(stages=stages), indent=2, sort_keys=True) + "\n")
        return executed

    try:
        build_metadata("first", "cmake-version-7")
        entry.write_text(original.replace("cmake-version-7", "cmake-version-8"))
        changed = build_metadata("version_change", "cmake-version-8")
        assert changed.get("EspIdfConfigure") == 1, changed
        entry.write_text(original)
        restored = build_metadata("version_return", "cmake-version-7")
        assert not restored.get("EspIdfConfigure"), restored
    finally:
        entry.write_text(original)
        subprocess.run(command + ["shutdown"], cwd=workspace, capture_output=True, timeout=60)


class EspIdfRamProbe:
    """Build small native/imported RAM variants and inspect their actual artifacts."""

    def __init__(self, root, options):
        from tests.support.image_fixture import esp_idf_prepare_ram_image

        self.root = root
        self.version = options.version or "6.1"
        self.chip = options.chip or "esp32c5"
        self.build_system = options.build_system or "v1"
        self.workspace = esp_idf_prepare_ram_image(root / "consumer", rules=root / "rules", version=self.version,
            chip=self.chip, build_system=self.build_system)
        self.command = [esp_idf_bazel(), "--nohome_rc", "--nosystem_rc", "--output_base=" + str(root / "output")]
        self.reused_action_cache = bool(options.action_cache)
        self.cache_options = ["--disk_cache=" + str(Path(options.action_cache).resolve() if options.action_cache else root / "actions")]
        if self.reused_action_cache:
            self.cache_options.append("--remote_download_regex=.*/_esp_idf_internal/[^/]+_config/model[.]json")
        if options.repository_cache:
            self.cache_options.append("--repository_cache=" + options.repository_cache)
        self.names = ["native_ram", "imported_ram", "native_pure", "imported_pure"]
        self.targets = ["//:" + name + "_image" for name in self.names]
        self.output_path = None
        self.profile_paths = {}
        self.report = dict(version=self.version, chip=self.chip, build_system=self.build_system,
            status="running", stages={}, reused_action_cache=self.reused_action_cache)

    def _artifact(self, relative):
        paths = list(self.output_path.glob("*/bin/" + relative))
        if len(paths) != 1 or not paths[0].is_file() or not paths[0].stat().st_size:
            raise AssertionError("Expected one nonempty artifact: " + relative)
        return paths[0]

    def _read_profile(self, model):
        resolved = json.loads(model.read_text())
        assert resolved["build_system"] == self.build_system, model
        return resolved["profiles"]["build"]

    def _profile(self, name):
        if name not in self.profile_paths:
            self.profile_paths[name] = self._artifact("_esp_idf_internal/" + name + "_config/model.json")
        return self._read_profile(self.profile_paths[name])

    def _direct_profile(self, name):
        result = subprocess.run(self.command + ["cquery", "//:" + name + "_config", "--output=files",
            "--@rules_esp_idf//:chip=" + self.chip, "--noshow_progress", *self.cache_options],
            cwd=self.workspace, capture_output=True, text=True, timeout=600, check=True)
        models = [line for line in result.stdout.splitlines() if line.endswith("/model.json")]
        assert len(models) == 1, models
        return self._read_profile(self.output_path.parent / models[0])

    def _build(self, stage, targets, expected_error=None, extra=()):
        profile = self.root / (stage + ".profile.gz")
        result = _esp_idf_smoke_command(self.command + ["build", *targets, "--jobs=4",
            "--noslim_profile", "--noshow_progress", "--profile=" + str(profile),
            *self.cache_options, *extra], self.workspace, self.root / (stage + ".log"))
        if result.returncode:
            server_log = self.root / "output/server/jvm.out"
            if server_log.is_file():
                shutil.copyfile(server_log, self.root / (stage + "-server.log"))
        if expected_error is None:
            if result.returncode:
                raise RuntimeError(result.stderr[-12000:])
        elif not result.returncode or not re.search(expected_error, result.stdout + result.stderr):
            raise AssertionError("Expected " + expected_error + ":\n" + result.stderr[-12000:])
        executed = execution_cache.esp_idf_local_spawn_mnemonics(profile)
        self.report["stages"][stage] = dict(executed_spawn_mnemonics=executed,
            expected_failure=expected_error is not None, processes=execution_cache.esp_idf_process_counts(result.stderr))
        return executed

    def _inspect(self, name):
        from elftools.elf.elffile import ELFFile

        profile = self._profile(name)
        config = profile["config_values"]
        assert config["IDF_TARGET"] == self.chip, name
        assert config["APP_BUILD_TYPE_RAM"] is True, name
        assert not config.get("APP_BUILD_USE_FLASH_SECTIONS"), name
        assert bool(config.get("APP_BUILD_TYPE_PURE_RAM_APP")) == name.endswith("pure"), name
        assert profile["size_policy"] == dict(type="ram_application"), name
        assert "elf2image" in profile["image"]["arguments"], name
        artifacts = {suffix: self._artifact(name + "_image/" + name + "_image." + suffix)
            for suffix in ("elf", "map", "bin")}
        # Read the native GNU linker's actual memory declarations, not a chip
        # address/size table maintained by this rules module.
        memory = artifacts["map"].read_text().split("Memory Configuration", 1)[1].split("Linker script and memory map", 1)[0]
        regions = [(region, int(origin, 16), int(size, 16)) for region, origin, size in
            re.findall(r"^(\S+)\s+0x([0-9a-fA-F]+)\s+0x([0-9a-fA-F]+)\b", memory, re.M)
            if region != "*default*" and int(size, 16)]
        assert regions, "Missing native linker RAM regions"
        binary = artifacts["bin"].read_bytes()
        magic, count, _, _, entry = struct.unpack_from("<BBBBI", binary)
        assert magic == 0xE9 and count and b"ESP_IDF_RAM_FIXTURE" in binary, name
        with artifacts["elf"].open("rb") as stream:
            elf = ELFFile(stream)
            assert elf.header["e_entry"] == entry, name
            loads = [segment for segment in elf.iter_segments()
                if segment["p_type"] == "PT_LOAD" and segment["p_memsz"]]
            assert loads and any(segment["p_flags"] & 1 and segment["p_vaddr"] <= entry
                < segment["p_vaddr"] + segment["p_memsz"] for segment in loads), name
            sections = []
            for section in elf.iter_sections():
                if not section["sh_flags"] & 2 or not section["sh_size"]:
                    continue
                # The SDK can keep .flash.* names while aliasing their placement
                # to SRAM. The resolved memory regions determine placement.
                start, size = section["sh_addr"], section["sh_size"]
                assert any(origin <= start and start + size <= origin + length
                    for _, origin, length in regions), (name, section.name, hex(start), size)
                sections.append(section.name)
        return dict(entry=entry, load_segments=len(loads), allocated_sections=sections,
            native_memory_regions=regions, conversion_arguments=profile["image"]["arguments"],
            sha256={suffix: hashlib.sha256(path.read_bytes()).hexdigest() for suffix, path in artifacts.items()})

    def _graph(self):
        from tests.support.cache_graph import EspIdfGraph

        result = subprocess.run(self.command + ["aquery", "deps(set(" + " ".join(self.targets) + "))",
            "--output=jsonproto", "--noshow_progress", *self.cache_options],
            cwd=self.workspace, capture_output=True, text=True, timeout=600)
        (self.root / "graph.log").write_text(result.stderr)
        if result.returncode:
            raise RuntimeError(result.stderr[-8000:])
        path = self.root / "graph.json"
        path.write_text(result.stdout)
        graph = EspIdfGraph(path)
        selected = set().union(*(graph.reachable("/bin/" + name + "_image/") for name in self.names))
        mnemonics = {graph.actions[index]["mnemonic"] for index in selected}
        # Bazel omits expanded map_directory children, including native linking.
        # Require the ordinary link boundary here; first-build profiles above
        # independently require actual EspIdfLink execution with an empty cache.
        assert {"EspIdfConfigure", "EspIdfLinkPlan", "EspIdfLinkOutputs", "EspIdfImage"} <= mnemonics, mnemonics
        assert not mnemonics & {"EspIdfPartitionTable", "EspIdfLayoutCompatibility", "EspIdfPartition", "EspIdfPackage"}, mnemonics
        for index in selected:
            action = graph.actions[index]
            if action["mnemonic"].startswith("EspIdf"):
                assert any(item["key"] == "block-network" for item in action.get("executionInfo", [])), action["mnemonic"]
        self.report["graph"] = dict(reachable_mnemonics=sorted(mnemonics),
            expanded_actions_in_aquery=False, image_has_no_publication_dependencies=True)

    def run(self):
        source = self.workspace / "main.c"
        defaults = self.workspace / "sdkconfig.ram"
        original_source, original_defaults = source.read_bytes(), defaults.read_bytes()
        try:
            executed = self._build("first", self.targets)
            # Resolve this Bazel instance's output tree after the first build,
            # independently of convenience symlinks and execroot repository names.
            output = subprocess.run(self.command + ["info", "output_path"], cwd=self.workspace,
                capture_output=True, text=True, timeout=180, check=True)
            self.output_path = Path(output.stdout.strip())
            if not self.reused_action_cache:
                assert {"EspIdfCompile", "EspIdfArchive", "EspIdfLink", "EspIdfImage"} <= set(executed), executed
            assert not set(executed) & {"EspIdfPartitionTable", "EspIdfLayoutCompatibility", "EspIdfPartition", "EspIdfPackage"}, executed
            self.report["images"] = {name: self._inspect(name) for name in self.names}
            assert not self._build("unchanged", self.targets), "Unchanged RAM build executed spawns"
            for name in self.names:
                assert self._inspect(name)["sha256"] == self.report["images"][name]["sha256"], name
            self._graph()
            self._build("flash", ["//:flash_package"])
            assert self._profile("native_flash")["size_policy"] == dict(type="app_partition")
            manifest = json.loads(self._artifact("flash_package/flasher_args.json").read_text())
            assert "flash_partition.bin" in manifest["flash_files"].values(), manifest
            for name in ("native_ram", "native_pure"):
                self._build(name + "_publication", ["//:" + name + "_partition"],
                    expected_error="RAM application has no flash partition placement",
                    extra=["--output_groups=esp_idf_layout_evidence"])
            defaults.write_text("CONFIG_APP_BUILD_TYPE_APP_2NDBOOT=y\n")
            self._build("defaults_change", ["//:native_ram_config"],
                extra=["--@rules_esp_idf//:chip=" + self.chip])
            changed = self._direct_profile("native_ram")
            assert not changed["config_values"].get("APP_BUILD_TYPE_RAM")
            assert changed["size_policy"] == dict(type="app_partition"), changed["size_policy"]
            defaults.write_bytes(original_defaults)
            self._build("defaults_return", ["//:native_ram_image"])
            restored = self._inspect("native_ram")["sha256"]
            for suffix in ("elf", "bin"):
                assert restored[suffix] == self.report["images"]["native_ram"]["sha256"][suffix]
            source.write_text("volatile unsigned char esp_idf_ram_overflow[2 * 1024 * 1024];\n"
                "void app_main(void) { esp_idf_ram_overflow[0] = 1; }\n")
            overflow = self._build("overflow", ["//:native_ram_image"],
                expected_error=r"overflowed|will not fit|not fit in region")
            assert overflow.get("EspIdfLink") and not overflow.get("EspIdfImage"), overflow
            self.report.update(status="passed", hardware_loading_tested=False)
        except BaseException as error:
            self.report.update(status="failed", error=str(error))
            raise
        finally:
            source.write_bytes(original_source)
            defaults.write_bytes(original_defaults)
            (self.root / "report.json").write_text(json.dumps(self.report, sort_keys=True, indent=2) + "\n")
            subprocess.run(self.command + ["shutdown"], cwd=self.workspace, capture_output=True, timeout=60)


def esp_idf_run_probe(probe, root, options=None):
    if probe == 'ram':
        EspIdfRamProbe(root, options).run()
        return
    if probe == 'project':
        esp_idf_project_probe(root, options)
        return
    if probe == 'configuration':
        esp_idf_configuration_probe(root, options)
        return
    if probe == 'smoke':
        context = esp_idf_network_listener() if options.network_probe else nullcontext(None)
        with context as listener:
            esp_idf_smoke(root, options, listener)
        return
    if probe == 'release':
        print(json.dumps(release_check.esp_idf_run(root, options.version), indent=2))
        return
    argv = ['esp_idf_sdk_test', '--work-dir', str(root / 'consumer'), '--output-base', str(root / 'output'), '--rules-root', str(root / 'rules')]
    if probe == 'build':
        print(json.dumps(execution_cache.esp_idf_run(root, esp_idf_bazel(), rules=root / "rules", **{name: getattr(options, name) for name in ("version", "chip", "build_system", "bootloader_build_system", "manifest_probe", "legacy_drivers", "repository_cache", "action_cache", "spawn_strategy") if options is not None and hasattr(options, name)}), indent=2, sort_keys=True))
        return
    if probe in ('image', 'bindings'):
        argv = ['esp_idf_image_test', '--report-dir', str(root / 'reports'), '--bazel', esp_idf_bazel(), '--rules-root', str(root / 'rules')]
        for name in ("version", "chip", "build_system", "bootloader_build_system"):
            if options is not None and getattr(options, name):
                argv += ["--" + name.replace("_", "-"), getattr(options, name)]
        if options is not None and options.manifest_probe:
            argv += ["--manifest-probe"]
        if options is not None and options.legacy_drivers:
            argv += ["--legacy-drivers"]
        if probe == 'bindings':
            argv += ['--bindings-only']
        with patch.object(sys, 'argv', argv):
            image_cache.esp_idf_main()
        return
    if probe == 'cache':
        tool = cache_check
        argv += ['--bazel', esp_idf_bazel()]
    elif probe == 'sdks':
        tool = multi_sdk_check
        argv += ['--check-isolation', '--check-mismatches']
    else:
        tool = execution_check if probe == 'execution' else multi_chip_check
        # Default fixtures stay bounded; explicit SDK/target selections must
        # reach the diagnostic instead of silently analyzing another SDK/chip.
        chips = options.chips or ([options.chip] if options.chip else ['esp32c5', 'esp32s3'])
        argv += ['--version', options.version or '6.1-beta1', '--chips', *chips]
        if probe == 'chips' and getattr(options, 'repository_cache', None):
            argv += ['--repository-cache', options.repository_cache]
        if probe == 'execution':
            argv += ['--execution-host', 'linux-arm64', '--aquery-output', str(root / 'worker-actions.json')]
    with patch.object(sys, 'argv', argv):
        tool.esp_idf_main()
    if probe == 'execution':
        graph = json.loads((root / 'worker-actions.json').read_text())
        productive = [action for action in graph['actions'] if action['mnemonic'].startswith('EspIdf')]
        assert productive, 'Foreign-worker graph contains no ESP-IDF actions'
        assert all(action.get('executionPlatform', '').endswith('//:worker') for action in productive), 'ESP-IDF action escaped the selected foreign worker'
        report = dict(worker='linux-arm64', productive_actions=len(productive),
                      execution_platforms=sorted({action['executionPlatform'] for action in productive}))
        (root / 'report.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')


def esp_idf_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe', choices=['cache', 'chips', 'sdks', 'execution', 'image', 'bindings', 'build', 'release', 'smoke', 'configuration', 'project', 'ram'], required=True)
    parser.add_argument("--reuse-archives-from", help="Optional existing output base with matching immutable tool extractions, consumed read-only by the isolated smoke fixture.")
    parser.add_argument("--repository-cache", help="Optional shared content-addressed download cache for smoke/build/configuration fixtures; output/action state remains isolated.")
    parser.add_argument("--spawn-strategy", choices=("sandboxed", "local"), default="sandboxed", help="Build/cache probe execution strategy; local proves functionality/reuse, not sandbox isolation.")
    parser.add_argument("--action-cache", help="Optional explicit disk cache for implementation-upgrade probes; the default cache is private and initially empty.")
    parser.add_argument("--version")
    parser.add_argument("--chip")
    parser.add_argument("--chips", nargs="+", help="Explicit target set for chips/execution graph probes.")
    parser.add_argument("--build-system", choices=("v1", "v2"))
    parser.add_argument("--bootloader-build-system", choices=("v1", "v2"))
    parser.add_argument("--manifest-probe", action="store_true")
    parser.add_argument("--network-probe", action="store_true", help="Linux smoke: poison imported CMake/Python acquisition and verify reachable controls.")
    parser.add_argument("--legacy-drivers", action="store_true")
    args = parser.parse_args()
    if args.chips and (args.probe not in ('chips', 'execution') or args.chip):
        parser.error("--chips requires a chips/execution probe and cannot accompany --chip")
    if args.spawn_strategy != "sandboxed" and args.probe != "build":
        parser.error("--spawn-strategy=local requires --probe=build")
    if args.network_probe and (args.probe != "smoke" or not args.manifest_probe):
        parser.error("--network-probe requires --probe=smoke and --manifest-probe")
    with tempfile.TemporaryDirectory(prefix='esp-idf-sdk-', dir=os.environ.get('TEST_TMPDIR')) as temporary:
        root = Path(temporary)
        esp_idf_materialize_rules(root / "rules")
        try:
            esp_idf_run_probe(args.probe, root, args)
        finally:
            esp_idf_preserve_evidence(root, args.probe)


if __name__ == '__main__':
    esp_idf_main()
