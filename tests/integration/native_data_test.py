"""Real SDK data producers, independent publication and measured cache replay."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from tests.support.execution_cache import esp_idf_local_spawn_mnemonics
from tests.support.paths import esp_idf_bazel, esp_idf_module_root


def esp_idf_bundle_certificates():
    """Two public fixture CAs; private keys never become project inputs or files."""
    from datetime import datetime
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    certificates = []
    # Origin: this test owns two distinct CAs and a fixed validity interval.
    # Rationale: add/remove an entry without depending on wall time or host trust.
    for serial, name in enumerate(("fixture original", "fixture additional"), 1):
        key = ec.generate_private_key(ec.SECP256R1())
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
        certificate = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject)
                       .public_key(key.public_key()).serial_number(serial)
                       .not_valid_before(datetime(2020, 1, 1)).not_valid_after(datetime(2100, 1, 1))
                       .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
                       .sign(key, hashes.SHA256()))
        certificates.append((certificate.public_bytes(serialization.Encoding.PEM),
                             subject.public_bytes(), key.public_key().public_bytes(
                                 serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)))
    return certificates


def esp_idf_check_bundle(payload, certificates):
    import struct

    # Origin: SDK 6.1 components/mbedtls/esp_crt_bundle/gen_crt_bundle.py,
    # CertificateBundle.create_bundle: little-endian uint32 offsets, then
    # uint16 subject/key lengths followed by DER subject and public-key bytes.
    # Rationale: inspect actual SDK output against the declared public CAs.
    count = len(certificates)
    offsets = struct.unpack_from("<" + "L" * count, payload)
    assert offsets[0] == struct.calcsize("<L") * count, offsets
    expected = sorted((name, key) for _, name, key in certificates)
    for offset, (name, key) in zip(offsets, expected):
        name_size, key_size = struct.unpack_from("<HH", payload, offset)
        start = offset + struct.calcsize("<HH")
        assert payload[start:start + name_size] == name
        assert payload[start + name_size:start + name_size + key_size] == key
    assert start + name_size + key_size == len(payload), "Unexpected bundle entries or trailing data"


def esp_idf_check_fat_timestamp(payload, timestamp):
    from datetime import datetime, timezone

    # Origin: SDK 6.1 fatfs_utils/entry.py ENTRY_FORMAT_SHORT_NAME and
    # fatfs_utils/utils.py DATE_ENTRY/TIME_ENTRY: write time/date at bytes
    # 22/24 of the 32-byte entry, a 1980-based year and two-second resolution.
    # Rationale: independently inspect this fixture's short entry in both raw
    # and wear-levelled output without relying on a host filesystem mount.
    name = b"MESSAGE TXT"
    assert payload.count(name) == 1, "Missing or ambiguous fixture FAT entry"
    offset = payload.index(name)
    time = int.from_bytes(payload[offset + 22:offset + 24], "little")
    date = int.from_bytes(payload[offset + 24:offset + 26], "little")
    actual = (1980 + (date >> 9), (date >> 5) & 15, date & 31,
              time >> 11, (time >> 5) & 63, (time & 31) * 2)
    expected = datetime.fromtimestamp(timestamp, timezone.utc)
    assert actual == (expected.year, expected.month, expected.day,
                      expected.hour, expected.minute, expected.second), (actual, expected)


def esp_idf_native_data_test(options):
    with tempfile.TemporaryDirectory(prefix="esp-idf-native-data-", dir=os.environ.get("TEST_TMPDIR")) as temporary:
        root = Path(temporary)
        # A nested Bazel input must be a regular source tree, independent of
        # the outer test's runfiles symlink graph and sandbox mount bindings.
        rules = root / "rules"
        shutil.copytree(esp_idf_module_root(), rules, symlinks=False,
                        ignore=shutil.ignore_patterns("bazel-*", ".git", "__pycache__"))
        workspace = root / "consumer"
        workspace.mkdir()
        (workspace / "main").mkdir()
        (workspace / "data").mkdir()
        nvs = options.producer == "nvs"
        bundle = options.producer == "certificate_bundle"
        certificates = esp_idf_bundle_certificates() if bundle else []
        if bundle:
            (workspace / "data/ca.pem").write_bytes(certificates[0][0])
        elif nvs:
            (workspace / "data/nvs.csv").write_text(
                "key,type,encoding,value\nstorage,namespace,,\nmessage,data,string,original filesystem content\n")
        else:
            (workspace / "data/message.txt").write_text("original filesystem content\n")
        (workspace / "MODULE.bazel").write_text(
            'module(name="native_data_test")\n'
            'bazel_dep(name="rules_esp_idf",version="0.0.0")\n'
            'local_path_override(module_name="rules_esp_idf",path=' + json.dumps(str(rules)) + ')\n'
            'idf=use_extension("@rules_esp_idf//esp_idf:extensions.bzl","esp_idf")\n'
            'idf.sdk(name="sdk",version=' + json.dumps(options.version) + ')\nuse_repo(idf,"sdk")\n')
        (workspace / ".bazelrc").write_text("common --enable_bzlmod\ncommon --lockfile_mode=off\nbuild --incompatible_strict_action_env\n")
        # Origin: 2000-01-01T12:34:56Z expressed as Unix seconds.
        # Rationale: PRESERVE_TIME uses explicit fixture metadata, never host ctime.
        file_timestamp = 946730096
        (workspace / "BUILD.bazel").write_text(
            'load("@rules_esp_idf//esp_idf:defs.bzl","esp_idf_config","esp_idf_import_project","esp_idf_image")\n'
            'esp_idf_import_project(name="project",cmake_lists="CMakeLists.txt",srcs=glob(["main/**","data/**"]),cmake_inputs=["partitions.csv"' + (',"data/nvs.csv"' if nvs else ',"data/ca.pem"' if bundle else '') + '])\n'
            'esp_idf_config(name="config",project=":project",sdk="@sdk//:sdk",build_system=' + json.dumps(options.build_system) + ',defaults=["sdkconfig.defaults"]' + (',file_timestamp=' + str(file_timestamp) if options.preserve_time else '') + ')\n')
        if bundle:
            build = workspace / "BUILD.bazel"
            build.write_text(build.read_text() + 'esp_idf_image(name="image",config=":config",chip=' + json.dumps(options.chip) + ')\n')
        entry = "tools/cmake/project.cmake" if options.build_system == "v1" else "tools/cmakev2/idf.cmake"
        project = ('cmake_minimum_required(VERSION 3.22)\ninclude($ENV{IDF_PATH}/' + entry + ')\n'
                   'project(native_data)\n')
        if options.build_system == "v2":
            # Origin: SDK examples/build_system/cmakev2/features/conditional_component.
            # Rationale: exercise the selected v2 lifecycle, not a classic entry
            # point mislabeled as v2; only publication demand executes later.
            project = '''cmake_minimum_required(VERSION 3.22)
include($ENV{IDF_PATH}/tools/cmakev2/idf.cmake)
project(native_data C CXX ASM)
idf_project_init()
idf_build_executable(${CMAKE_PROJECT_NAME}.elf COMPONENTS main esptool_py)
idf_build_binary(${CMAKE_PROJECT_NAME}.elf OUTPUT_FILE "${CMAKE_BINARY_DIR}/${CMAKE_PROJECT_NAME}.bin" TARGET app_binary)
idf_flash_binary(app_binary TARGET app-flash NAME "app" FLASH)
idf_check_binary_size(app_binary)
add_custom_target(app ALL DEPENDS app_binary)
idf_build_generate_flasher_args()
idf_build_generate_metadata(BINARY app_binary)
'''
        (workspace / "CMakeLists.txt").write_text(project)
        kind = "mbedtls" if bundle else "nvs_flash" if nvs else "fatfs" if options.producer.startswith("fatfs") else "spiffs"
        function = {"spiffs": "spiffs_create_partition_image", "fatfs": "fatfs_create_rawflash_image", "fatfs_wl": "fatfs_create_spiflash_image", "nvs": "nvs_create_partition_image", "certificate_bundle": ""}[options.producer]
        (workspace / "main/CMakeLists.txt").write_text(
            'idf_component_register(SRCS "main.c" REQUIRES ' + kind + ')\n' + ('' if bundle else function + '(storage ' + ('../data/nvs.csv' if nvs else '../data') + ' FLASH_IN_PROJECT' + (' PRESERVE_TIME' if options.preserve_time else '') + ')\n'))
        (workspace / "main/main.c").write_text("void app_main(void) {}\n")
        subtype = "0x40" if bundle else "nvs" if nvs else "fat" if kind == "fatfs" else "spiffs"
        (workspace / "partitions.csv").write_text(
            "factory,app,factory,0x10000,1M\nstorage,data," + subtype + ",,256K\n")
        (workspace / "sdkconfig.defaults").write_text(
            'CONFIG_PARTITION_TABLE_CUSTOM=y\nCONFIG_PARTITION_TABLE_CUSTOM_FILENAME="partitions.csv"\n')
        if bundle:
            defaults = workspace / "sdkconfig.defaults"
            defaults.write_text(defaults.read_text() + 'CONFIG_MBEDTLS_CERTIFICATE_BUNDLE=y\nCONFIG_MBEDTLS_CERTIFICATE_BUNDLE_DEFAULT_NONE=y\nCONFIG_MBEDTLS_CUSTOM_CERTIFICATE_BUNDLE=y\nCONFIG_MBEDTLS_CUSTOM_CERTIFICATE_BUNDLE_PATH="data/ca.pem"\n')
        command = [esp_idf_bazel(), "--nohome_rc", "--nosystem_rc", "--output_base=" + str(root / "output")]
        flags = ["--jobs=4", "--noshow_progress", "--@rules_esp_idf//:chip=" + options.chip,
                 "--output_groups=" + ("esp_idf_compile_plan" if bundle else "esp_idf_native_publication")]
        if options.repository_cache:
            flags.append("--repository_cache=" + options.repository_cache)
        if bundle:
            # Inspect only these declared intermediate artifacts on clean replay;
            # a cached top-level plan need not otherwise materialize its inputs.
            flags.append("--remote_download_regex=(.*/image/generated_sources(/.*)?|.*/_esp_idf_internal/config/model[.]json)")
        disk_cache = root / "disk_cache"
        flags.append("--disk_cache=" + str(disk_cache))
        report, original = {}, None
        stages = ("first", "unchanged", "edit", "return") + (("timestamp", "timestamp_return") if options.preserve_time else ()) + ("replay",)
        for stage in stages:
            if stage == "edit":
                if bundle:
                    (workspace / "data/ca.pem").write_bytes(b"".join(cert[0] for cert in certificates))
                elif nvs:
                    (workspace / "data/nvs.csv").write_text("key,type,encoding,value\nstorage,namespace,,\nmessage,data,string,modified filesystem content\n")
                else:
                    (workspace / "data/message.txt").write_text("modified filesystem content\n")
            if stage == "return":
                if bundle:
                    (workspace / "data/ca.pem").write_bytes(certificates[0][0])
                elif nvs:
                    (workspace / "data/nvs.csv").write_text("key,type,encoding,value\nstorage,namespace,,\nmessage,data,string,original filesystem content\n")
                else:
                    (workspace / "data/message.txt").write_text("original filesystem content\n")
            if stage in ("timestamp", "timestamp_return"):
                # Origin: one FAT timestamp tick is two seconds.
                # Rationale: vary only declared metadata, preserving all payloads.
                previous, current = map(str, (file_timestamp, file_timestamp + 2) if stage == "timestamp" else (file_timestamp + 2, file_timestamp))
                build = workspace / "BUILD.bazel"
                declaration = build.read_text()
                assert declaration.count("file_timestamp=" + previous) == 1
                build.write_text(declaration.replace("file_timestamp=" + previous, "file_timestamp=" + current))
            if stage == "replay":
                subprocess.run(command + ["clean"], cwd=workspace, check=True, capture_output=True)
            profile = root / (stage + ".profile.gz")
            result = subprocess.run(command + ["build", "//:image" if bundle else "//:config", *flags, "--profile=" + str(profile)], cwd=workspace, text=True, capture_output=True)
            if result.returncode:
                raise RuntimeError(result.stdout + result.stderr)
            if bundle:
                generated = list((workspace / "bazel-out").glob("*/bin/image/generated_sources"))
                binaries = [path for tree in generated for path in tree.rglob("x509_crt_bundle")]
                models = list((workspace / "bazel-out").glob("*/bin/_esp_idf_internal/config/model.json"))
                assert len(models) == 1, (stage, models)
                model = json.loads(models[0].read_text())["profiles"]["build"]
                assert model["config_values"].get("MBEDTLS_CERTIFICATE_BUNDLE"), "SDK bundle option not enabled"
                assert model["config_values"].get("MBEDTLS_CUSTOM_CERTIFICATE_BUNDLE"), "Custom CA input not selected"
                assert len(binaries) == 1, dict(stage=stage, generated=list(map(str, generated)),
                    native_bundle_outputs=[key for key in model["native_producers"] if "x509_crt_bundle" in key])
                binary = binaries[0]
            else:
                binary = workspace / "bazel-bin/_esp_idf_internal/config/native_publication/storage.bin"
            payload = binary.read_bytes()
            assert payload, stage
            if bundle:
                esp_idf_check_bundle(payload, certificates if stage == "edit" else certificates[:1])
            else:
                expected_content = b"modified filesystem content" if stage == "edit" else b"original filesystem content"
                assert expected_content in payload, (stage, options.producer, "missing declared content")
                if options.preserve_time:
                    esp_idf_check_fat_timestamp(payload, file_timestamp + (2 if stage == "timestamp" else 0))
            digest = hashlib.sha256(payload).hexdigest()
            processes = esp_idf_local_spawn_mnemonics(profile)
            assert not set(processes).intersection({"EspIdfCompile", "EspIdfArchive", "EspIdfLink", "EspIdfImage"}), processes
            if original is None:
                original = digest
            if stage in ("unchanged", "return", "timestamp_return", "replay"):
                assert digest == original, (stage, digest, original)
            if stage in ("edit", "timestamp"):
                assert digest != original, stage
            if stage == "timestamp":
                productive = {name: count for name, count in processes.items() if name.startswith("EspIdf")}
                assert productive.get("EspIdfGenerateSources") == 1, productive
                assert set(productive) <= {"EspIdfGeneratorPlan", "EspIdfGenerateSources"}, productive
            if stage in ("unchanged", "timestamp_return", "replay"):
                assert not any(name.startswith("EspIdf") for name in processes), (stage, processes)
            report[stage] = dict(sha256=digest, processes=processes, size=len(payload))
        report.update(requested_sdk=options.version, chip=options.chip,
                      build_system=options.build_system, producer=options.producer,
                      preserve_time=options.preserve_time)
        output = os.environ.get("TEST_UNDECLARED_OUTPUTS_DIR")
        if output:
            Path(output).mkdir(parents=True, exist_ok=True)
            (Path(output) / "native-data.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
        print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--producer", "--filesystem", dest="producer", choices=("spiffs", "fatfs", "fatfs_wl", "nvs", "certificate_bundle"), default="spiffs")
    parser.add_argument("--version", default="6.1")
    parser.add_argument("--chip", default="esp32c5")
    parser.add_argument("--build-system", choices=("v1", "v2"), default="v1")
    parser.add_argument("--repository-cache")
    parser.add_argument("--preserve-time", action="store_true")
    esp_idf_native_data_test(parser.parse_args())
