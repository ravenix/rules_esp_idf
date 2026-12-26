"""Independent app/TEE unit caches, shared interfaces and checked publication."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from esp_idf.private.runtime.security import esp_idf_secure
from tests.support.execution_cache import esp_idf_local_spawn_mnemonics, esp_idf_process_counts
from tests.support.paths import esp_idf_bazel, esp_idf_module_root


def esp_idf_tee_test(options):
    with tempfile.TemporaryDirectory(prefix="esp-idf-tee-", dir=os.environ.get("TEST_TMPDIR")) as temporary:
        root = Path(temporary)
        rules, workspace = root / "rules", root / "consumer"
        shutil.copytree(esp_idf_module_root(), rules, symlinks=False, ignore=shutil.ignore_patterns("bazel-*", ".git", "__pycache__"))
        workspace.mkdir()
        (workspace / "MODULE.bazel").write_text('module(name="tee_test")\nbazel_dep(name="rules_esp_idf",version="0.0.0")\nlocal_path_override(module_name="rules_esp_idf",path=' + json.dumps(str(rules)) + ')\nidf=use_extension("@rules_esp_idf//esp_idf:extensions.bzl","esp_idf")\nidf.sdk(name="sdk",version="6.1")\nuse_repo(idf,"sdk","sdk_sources")\ncomponents=use_extension("@rules_esp_idf//esp_idf:component_manager.bzl","esp_idf_component_manager")\ncomponents.from_manifest(name="tee_components",manifest="@sdk_sources//:components/esp_tee/subproject/main/idf_component.yml",sdk="@sdk//:sdk")\nuse_repo(components,"tee_components")\n')
        (workspace / ".bazelrc").write_text("common --enable_bzlmod\ncommon --lockfile_mode=off\nbuild --incompatible_strict_action_env\n")
        # Origin: SDK tee_basic's secure-memory defaults and the module example's
        # explicit 64 KiB table profile. Keep the SDK bootloader size check active.
        (workspace / "sdkconfig.defaults").write_text('CONFIG_SECURE_ENABLE_TEE=y\nCONFIG_PARTITION_TABLE_SINGLE_APP_TEE=y\nCONFIG_SECURE_TEE_ATTESTATION=n\nCONFIG_MBEDTLS_TEE_SEC_STG_ECDSA_SIGN=n\nCONFIG_SECURE_TEE_IRAM_SIZE=0xC000\nCONFIG_PARTITION_TABLE_OFFSET=0x10000\n')
        (workspace / "main.c").write_text('void app_main(void) {}\n')
        (workspace / "main").mkdir()
        (workspace / "CMakeLists.txt").write_text('cmake_minimum_required(VERSION 3.22)\ninclude($ENV{IDF_PATH}/tools/cmake/project.cmake)\nidf_build_set_property(MINIMAL_BUILD ON)\nproject(tee_app)\n')
        (workspace / "main/CMakeLists.txt").write_text('idf_component_register(SRCS "../main.c" REQUIRES esp_tee esp_driver_uart esp_driver_usb_serial_jtag vfs)\n')
        (workspace / "service").mkdir()
        # Match the SDK example's public include directory: exporting the
        # implementation directory makes its .c files possible textual inputs.
        (workspace / "service/include").mkdir()
        (workspace / "service/include/service.h").write_text('#pragma once\nint test_secure_service(int value);\n')
        (workspace / "service/CMakeLists.txt").write_text('idf_build_get_property(secure ESP_TEE_BUILD)\nset(srcs)\nif(secure)\n set(srcs "service.c")\nendif()\nidf_component_register(SRCS ${srcs} INCLUDE_DIRS "include" PRIV_REQUIRES main)\n')
        service = workspace / "service/service.c"
        service.write_text('int _ss_test_secure_service(int value) { return value + 1; }\n')
        # Origin: SDK tee_basic's sec_srv_tbl_example.yml uses custom IDs 200/201.
        # Rationale: exercise an interface edit outside the SDK default ID table.
        (workspace / "service/services.yml").write_text('secure_services:\n  - family: test\n    entries:\n      - id: 200\n        type: custom\n        function: test_secure_service\n        args: 1\n')
        (workspace / "BUILD.bazel").write_text('''load("@rules_esp_idf//esp_idf:defs.bzl","esp_idf_import_project","esp_idf_import_component","esp_idf_config","esp_idf_image","esp_idf_partition","esp_idf_package")
esp_idf_import_component(name="service",cmake_lists="service/CMakeLists.txt",srcs=["service/service.c","service/services.yml","service/include/service.h"],component_name="service")
esp_idf_import_component(name="app_service",cmake_lists="service/CMakeLists.txt",srcs=["service/services.yml","service/include/service.h"],component_name="service")
esp_idf_import_project(name="project",cmake_lists="CMakeLists.txt",srcs=["main.c","main/CMakeLists.txt"])
esp_idf_config(name="app_config",project=":project",sdk="@sdk//:sdk",build_system="v1",defaults=["sdkconfig.defaults"],tee_mode="application",tee_services=[":app_service"],tee_service_yaml=["service/services.yml"])
filegroup(name="table",srcs=[":app_config"],output_group="esp_idf_partition_table")
esp_idf_config(name="tee_config",project="@sdk//:tee",sdk="@sdk//:sdk",build_system="v1",defaults=["sdkconfig.defaults"],tee_mode="secure",tee_partition_table=":table",tee_deps=["@tee_components//:components"],tee_services=[":service"],tee_service_yaml=["service/services.yml"])
esp_idf_config(name="boot_config",project="@sdk//:bootloader",sdk="@sdk//:sdk",build_system="v1",defaults=["sdkconfig.defaults"])
esp_idf_image(name="app_image",config=":app_config",chip="esp32c5")
esp_idf_image(name="tee_image",config=":tee_config",chip="esp32c5")
esp_idf_image(name="boot_image",config=":boot_config",chip="esp32c5")
esp_idf_partition(name="app",image=":app_image",partition="factory")
esp_idf_partition(name="tee",image=":tee_image",layout=":app_image",partition="tee")
esp_idf_partition(name="boot",image=":boot_image",layout=":app_image",partition="bootloader")
esp_idf_package(name="package",partitions=[":app",":tee",":boot"])
''')
        key = workspace / "private.pem"
        if options.signed:
            esp_idf_secure(["generate-signing-key", "--version", "2", str(key)])
            defaults = workspace / "sdkconfig.defaults"
            defaults.write_text(defaults.read_text() + 'CONFIG_SECURE_BOOT=y\nCONFIG_SECURE_BOOT_V2_ENABLED=y\nCONFIG_SECURE_BOOT_BUILD_SIGNED_BINARIES=y\nCONFIG_SECURE_BOOT_SIGNING_KEY="release.pem"\n')
            build = workspace / "BUILD.bazel"
            text = build.read_text().replace('"esp_idf_package")', '"esp_idf_package","esp_idf_signing_key")')
            text += 'esp_idf_signing_key(name="release",sdk="@sdk//:sdk",key="private.pem",version=2,logical_name="release.pem")\n'
            text = text.replace('defaults=["sdkconfig.defaults"]', 'defaults=["sdkconfig.defaults"],signing_key=":release"')
            for name in ("app_image", "tee_image", "boot_image"):
                text = text.replace('esp_idf_image(name="' + name + '"', 'esp_idf_image(signing_keys=[":release"],name="' + name + '"')
            build.write_text(text)
            original_key = key.read_bytes()
        command = [esp_idf_bazel(), "--nohome_rc", "--nosystem_rc", "--output_base=" + str(root / "output")]
        flags = ["--jobs=4", "--noshow_progress", "--disk_cache=" + (options.disk_cache or str(root / "cache"))]
        if options.repository_cache:
            flags += ["--repository_cache=" + options.repository_cache]
        # A shared warm cache may already contain the fixed +2/id-201 edits from
        # an earlier run. Body comments and interface names keep probe inputs
        # fresh without changing baseline bytes, SDK IDs or compiler directives.
        nonce = hashlib.sha256(str(root).encode()).hexdigest()
        original, report = None, {"mutation_nonce": nonce}
        stages = ("first", "unchanged") + (("key", "key_return") if options.signed else ()) + ("tee", "tee_return", "app", "app_return", "interface", "interface_return", "replay")
        for stage in stages:
            if stage == "key":
                key.unlink()
                esp_idf_secure(["generate-signing-key", "--version", "2", str(key)])
            if stage == "key_return":
                key.write_bytes(original_key)
            interface = workspace / "service/services.yml"
            if stage == "interface":
                original_interface = interface.read_text()
                original_service = service.read_text()
                header = workspace / "service/include/service.h"
                original_header = header.read_text()
                function = "test_secure_service_" + nonce
                interface.write_text(original_interface.replace("id: 200", "id: 201").replace("function: test_secure_service", "function: " + function))
                service.write_text(original_service.replace("_ss_test_secure_service(", "_ss_" + function + "("))
                header.write_text(original_header.replace("test_secure_service(", function + "("))
            if stage == "interface_return":
                interface.write_text(original_interface)
                service.write_text(original_service)
                header.write_text(original_header)
            if stage == "tee":
                service.write_text('int _ss_test_secure_service(int value) { return value + 2; }\n/* cache probe ' + nonce + ' */\n')
            if stage == "tee_return":
                service.write_text('int _ss_test_secure_service(int value) { return value + 1; }\n')
            if stage == "app":
                (workspace / "main.c").write_text('void app_main(void) { volatile int value=1; (void)value; }\n/* cache probe ' + nonce + ' */\n')
            if stage == "app_return":
                (workspace / "main.c").write_text('void app_main(void) {}\n')
            if stage == "replay":
                subprocess.run(command + ["clean"], cwd=workspace, capture_output=True, check=True)
            profile = root / (stage + ".profile.gz")
            result = subprocess.run(command + ["build", "//:package", *flags, "--profile=" + str(profile)], cwd=workspace, text=True, capture_output=True)
            if result.returncode:
                raise RuntimeError(result.stdout + result.stderr)
            output = os.environ.get("TEST_UNDECLARED_OUTPUTS_DIR")
            if output:
                Path(output).mkdir(parents=True, exist_ok=True)
                shutil.copy2(profile, Path(output) / profile.name)
            digests = {name + "_image": hashlib.sha256((workspace / ("bazel-bin/package/" + name + ".bin")).read_bytes()).hexdigest() for name in ("app", "tee", "boot")}
            if options.signed:
                public = root / "probe-public.bin"
                esp_idf_secure(["extract-public-key", "--version", "2", "--keyfile", str(key), str(public)])
                for name in ("app", "tee", "boot"):
                    esp_idf_secure(["verify-signature", "--version", "2", "--keyfile", str(public), str(workspace / ("bazel-bin/package/" + name + ".bin"))])
            processes = esp_idf_local_spawn_mnemonics(profile)
            productive = {name: count for name, count in processes.items() if name.startswith("EspIdf")}
            if original is None:
                original = digests
            elif stage == "key":
                assert productive == {"EspIdfSign": 3, "EspIdfVerifySignature": 3, "EspIdfPartition": 3, "EspIdfPackage": 1}, productive
                assert all(digests[name] != original[name] for name in digests), digests
            elif stage == "interface":
                assert digests["tee_image"] != original["tee_image"] and digests["boot_image"] == original["boot_image"], digests
                assert productive.get("EspIdfCompile", 0) > 0, productive
            elif stage in ("tee", "app"):
                changed = stage + "_image"
                assert digests[changed] != original[changed]
                assert all(digests[name] == original[name] for name in digests if name != changed), (stage, digests)
                assert productive.get("EspIdfCompile") == 1, (stage, productive)
            else:
                assert not productive and digests == original, (stage, productive)
            runners = esp_idf_process_counts(result.stderr)
            if stage == "replay":
                assert runners.get("disk cache hit", 0) > 0, runners
            report[stage] = dict(sha256=digests, processes=processes, runners=runners)
            print(stage, productive, flush=True)
        output = os.environ.get("TEST_UNDECLARED_OUTPUTS_DIR")
        if output:
            Path(output).mkdir(parents=True, exist_ok=True)
            (Path(output) / "tee-cache.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--signed", action="store_true")
    parser.add_argument("--repository-cache")
    parser.add_argument("--disk-cache")
    esp_idf_tee_test(parser.parse_args())
