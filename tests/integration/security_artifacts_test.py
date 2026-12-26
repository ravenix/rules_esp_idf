"""Real SDK security actions and key/payload cache boundaries, without hardware."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from esp_idf.private.runtime.security import esp_idf_secure
from tests.support.execution_cache import esp_idf_local_spawn_mnemonics, esp_idf_process_counts
from tests.support.paths import esp_idf_bazel, esp_idf_module_root


def esp_idf_table_profile_probe(root, workspace, command, flags, key, report, modes=None):
    defaults = workspace / "sdkconfig.defaults"
    original = defaults.read_text()
    build = workspace / "BUILD.bazel"
    original_build = build.read_text()
    baseline = None
    original_key = key.read_bytes()
    for mode in modes or ("automatic", "manual", "unsigned"):
        automatic = mode == "automatic"
        content = original if automatic else original.replace("CONFIG_SECURE_BOOT_BUILD_SIGNED_BINARIES=y", "CONFIG_SECURE_BOOT_BUILD_SIGNED_BINARIES=n")
        # The SDK's manual ECDSA profile selects a public verification resource.
        # Declare that generated File through the existing CMake input boundary;
        # a private signing binding must not invent a project input path.
        if mode == "manual":
            content += 'CONFIG_SECURE_BOOT_VERIFICATION_KEY="release/public_key.bin"\n'
            build.write_text(original_build.replace('cmake_inputs=["partitions.csv"]', 'cmake_inputs=["partitions.csv",":release"]'))
        else:
            build.write_text(original_build)
        if mode == "unsigned":
            content = "\n".join(line for line in content.splitlines() if not line.startswith("CONFIG_SECURE_")) + "\n"
        defaults.write_text(content)
        selected = [flag for flag in flags if not flag.startswith("--output_groups=")]
        selected.append("--output_groups=default,esp_idf_partition_table,esp_idf_deployment_partition_table,esp_idf_signature_evidence")
        phases = ("first", "unchanged", "key", "key_return") if mode == "unsigned" else ("first", "unchanged")
        for phase in phases:
            if phase == "key":
                key.unlink()
                esp_idf_secure(["generate-signing-key", "--version", "1", str(key)])
            if phase == "key_return":
                key.write_bytes(original_key)
            name = mode + ("_" + phase if phase != "first" else "")
            profile = root / (name + ".profile.gz")
            result = subprocess.run(command + ["build", "//:app_config", *selected, "--profile=" + str(profile)], cwd=workspace, text=True, capture_output=True)
            if result.returncode:
                raise RuntimeError(result.stdout + result.stderr)
            productive = {name: count for name, count in esp_idf_local_spawn_mnemonics(profile).items() if name.startswith("EspIdf")}
            assert not set(productive).intersection({"EspIdfCompile", "EspIdfArchive", "EspIdfLink", "EspIdfImage"}), productive
            if phase in ("unchanged", "key_return"):
                assert not productive, productive
            if mode == "unsigned":
                assert not productive.get("EspIdfSign"), productive
                if phase == "key":
                    assert not productive.get("EspIdfVerifySignature"), productive
            binary = workspace / "bazel-bin/app_config/signed/app_config.bin"
            raw = workspace / "bazel-bin/app_config/partition_table.bin"
            public = root / "table-public.bin"
            esp_idf_secure(["extract-public-key", "--version", "1", "--keyfile", str(key), str(public)])
            if mode == "unsigned":
                assert binary.read_bytes() == raw.read_bytes()
            else:
                esp_idf_secure(["verify-signature", "--version", "1", "--keyfile", str(public), str(binary)])
            raw_digest = hashlib.sha256(raw.read_bytes()).hexdigest()
            if baseline is None:
                baseline = raw_digest
            assert raw_digest == baseline
            model = json.loads((workspace / "bazel-bin/_esp_idf_internal/app_config/model.json").read_text())
            assert bool(model["profiles"]["build"]["config_values"].get("SECURE_BOOT_BUILD_SIGNED_BINARIES")) == automatic
            report[name] = dict(processes=productive, raw_sha256=raw_digest, signed_sha256=hashlib.sha256(binary.read_bytes()).hexdigest())
        if mode == "manual":
            profile = root / "manual-boot-config.profile.gz"
            result = subprocess.run(command + ["build", "//:boot_config", *[flag for flag in flags if not flag.startswith("--output_groups=")], "--profile=" + str(profile)], cwd=workspace, text=True, capture_output=True)
            if result.returncode:
                raise RuntimeError(result.stdout + result.stderr)
            productive = {name: count for name, count in esp_idf_local_spawn_mnemonics(profile).items() if name.startswith("EspIdf")}
            assert not set(productive).intersection({"EspIdfCompile", "EspIdfArchive", "EspIdfLink", "EspIdfImage", "EspIdfSign"}), productive
            report["manual_boot_config"] = dict(processes=productive)
    output = os.environ.get("TEST_UNDECLARED_OUTPUTS_DIR")
    if output:
        Path(output).mkdir(parents=True, exist_ok=True)
        (Path(output) / "table-profiles.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps(report, sort_keys=True, indent=2))


def esp_idf_security_artifacts_test(options):
    with tempfile.TemporaryDirectory(prefix="esp-idf-security-artifacts-", dir=os.environ.get("TEST_TMPDIR")) as temporary:
        root = Path(temporary)
        rules, workspace = root / "rules", root / "consumer"
        shutil.copytree(esp_idf_module_root(), rules, symlinks=False,
                        ignore=shutil.ignore_patterns("bazel-*", ".git", "__pycache__"))
        workspace.mkdir()
        (workspace / "MODULE.bazel").write_text(
            'module(name="security_artifacts_test")\nbazel_dep(name="rules_esp_idf",version="0.0.0")\n'
            'local_path_override(module_name="rules_esp_idf",path=' + json.dumps(str(rules)) + ')\n'
            'idf=use_extension("@rules_esp_idf//esp_idf:extensions.bzl","esp_idf")\n'
            'idf.sdk(name="sdk",version=' + json.dumps(options.version) + ')\nuse_repo(idf,"sdk")\n')
        (workspace / ".bazelrc").write_text("common --enable_bzlmod\ncommon --lockfile_mode=off\nbuild --incompatible_strict_action_env\n")
        (workspace / "BUILD.bazel").write_text(
            'load("@rules_esp_idf//esp_idf:defs.bzl","esp_idf_project","esp_idf_config","esp_idf_image","esp_idf_partition","esp_idf_signing_key")\n'
            'esp_idf_project(name="project",project_name="signed_data",project_version="1")\n'
            'esp_idf_config(name="config",project=":project",sdk="@sdk//:sdk",build_system="v1")\n'
            'esp_idf_signing_key(name="release",sdk="@sdk//:sdk",key="private.pem",version=' + str(options.signature_version) + ',logical_name="release.pem")\n'
            'esp_idf_image(name="layout",config=":config",chip=' + json.dumps(options.chip) + ')\n'
            'esp_idf_partition(name="signed",src="payload.bin",layout=":layout",partition="storage",signing_keys=[":release"])\n'
            'esp_idf_partition(name="reused",src=":signed",layout=":layout",partition="backup")\n')
        payload = workspace / "payload.bin"
        payload.write_bytes(b"explicit release payload\n")
        targets, names = ["//:signed", "//:reused"], ["signed"]
        if options.native_image:
            (workspace / "main.c").write_text("void app_main(void) {}\n")
            payload = workspace / "main.c"
            v1 = options.signature_version == 1
            reserved_boot_region = v1 or (options.package and not options.ota_only)
            native_policy = ('CONFIG_SECURE_BOOT=y\nCONFIG_SECURE_BOOT_V1_ENABLED=y\nCONFIG_SECURE_BOOTLOADER_REFLASHABLE=y\n'
                             if v1 else 'CONFIG_SECURE_BOOT=y\nCONFIG_SECURE_BOOT_V2_ENABLED=y\n')
            if options.one_time:
                if not v1 or not options.package or options.ota_only:
                    raise ValueError("One-time fixture requires a native V1 bootstrap package")
                native_policy = 'CONFIG_SECURE_BOOT=y\nCONFIG_SECURE_BOOT_V1_ENABLED=y\nCONFIG_SECURE_BOOTLOADER_ONE_TIME_FLASH=y\nCONFIG_SECURE_BOOTLOADER_REFLASHABLE=n\n'
            (workspace / "sdkconfig.defaults").write_text(
                ('CONFIG_SECURE_SIGNED_APPS_NO_SECURE_BOOT=y\nCONFIG_SECURE_SIGNED_ON_UPDATE_NO_SECURE_BOOT=y\n' if options.ota_only else native_policy) +
                'CONFIG_SECURE_SIGNED_APPS=y\n' + ('CONFIG_SECURE_SIGNED_APPS_ECDSA_SCHEME=y\n' if v1 else 'CONFIG_SECURE_SIGNED_APPS_RSA_SCHEME=y\n') +
                'CONFIG_SECURE_BOOT_BUILD_SIGNED_BINARIES=y\nCONFIG_SECURE_BOOT_SIGNING_KEY="release.pem"\n' + ('CONFIG_PARTITION_TABLE_CUSTOM=y\nCONFIG_PARTITION_TABLE_CUSTOM_FILENAME="partitions.csv"\nCONFIG_ESPTOOLPY_FLASHSIZE_4MB=y\n' if options.package else ''))
            if reserved_boot_region:
                # Origin: this fixture's explicit flash geometry.
                # Rationale: leave 64 KiB before the table for native secure
                # bootloaders/signatures and the V1 reflash envelope.
                defaults = workspace / "sdkconfig.defaults"
                defaults.write_text(defaults.read_text() + 'CONFIG_PARTITION_TABLE_OFFSET=0x10000\n')
            # Origin: ESP32 has no USB Serial/JTAG peripheral; this V1 case uses UART.
            # Rationale: select the fixture's actual console inputs, not an unavailable driver.
            console = '"@sdk//components:esp_driver_uart","@sdk//components:vfs"' + ('' if options.chip == 'esp32' else ',"@sdk//components:esp_driver_usb_serial_jtag"')
            (workspace / "BUILD.bazel").write_text(
                'load("@rules_esp_idf//esp_idf:defs.bzl","esp_idf_project","esp_idf_component","esp_idf_config","esp_idf_image","esp_idf_signing_key")\n'
                'esp_idf_signing_key(name="release",sdk="@sdk//:sdk",key="private.pem",version=' + str(options.signature_version) + ',logical_name="release.pem")\n'
                'esp_idf_component(name="main",srcs=["main.c"],deps=[' + console + '])\n'
                'esp_idf_project(name="project",project_name="signed_app",project_version="1",deps=[":main"])\n'
                'esp_idf_config(name="app_config",project=":project",sdk="@sdk//:sdk",build_system="v1",defaults=["sdkconfig.defaults"],signing_key=":release")\n'
                'esp_idf_config(name="boot_config",project="@sdk//:bootloader",sdk="@sdk//:sdk",build_system="v1",defaults=["sdkconfig.defaults"],signing_key=":release")\n'
                'esp_idf_image(name="signed_app",config=":app_config",chip=' + json.dumps(options.chip) + ',signing_keys=[":release"])\n'
                'esp_idf_image(name="signed_boot",config=":boot_config",chip=' + json.dumps(options.chip) + ',signing_keys=[":release"])\n')
            targets, names = ["//:signed_app", "//:signed_boot"], ["signed_app", "signed_boot"]
            if options.package:
                (workspace / "partitions.csv").write_text("nvs,data,nvs,0x9000,0x6000,\notadata,data,ota,0xf000,0x2000,\nfactory,app,factory,0x20000,0x100000,\nota_0,app,ota_0,0x120000,0x100000,\ncustom_data,data,0x40,0x320000,0x10000,\n")
                if reserved_boot_region:
                    # Origin: this fixture's explicit 4 MiB flash layout.
                    # Rationale: reserve 64 KiB before the table for the V1
                    # bootloader/envelope; move data slots with that table.
                    table = workspace / "partitions.csv"
                    table.write_text(table.read_text().replace('0x9000,0x6000', '0x11000,0x6000').replace('0xf000,0x2000', '0x17000,0x2000'))
                (workspace / "data.bin").write_bytes(b"signed partition payload\n")
                build = (workspace / "BUILD.bazel").read_text().replace('"esp_idf_signing_key")', '"esp_idf_signing_key","esp_idf_partition","esp_idf_package")')
                build = build.replace('project_version="1",deps=[":main"])', 'project_version="1",deps=[":main"],cmake_inputs=["partitions.csv"])')
                boot = "raw_boot" if options.ota_only or options.one_time else "signed_boot"
                if options.ota_only or options.one_time:
                    build = build.replace('esp_idf_image(name="signed_boot",config=":boot_config",chip=' + json.dumps(options.chip) + ',signing_keys=[":release"])', 'esp_idf_image(name="raw_boot",config=":boot_config",chip=' + json.dumps(options.chip) + ')')
                    names.remove("signed_boot")
                for name, image, partition in (("app", "signed_app", "factory"), ("boot", boot, "bootloader")):
                    build += 'esp_idf_partition(name="' + name + '",image=":' + image + '",layout=":signed_app",partition="' + partition + '")\n'
                build += 'esp_idf_partition(name="data",src="data.bin",layout=":signed_app",partition="custom_data",signing_keys=[":release"])\nesp_idf_package(name="package",partitions=[":app",":boot",":data"])\n'
                if options.one_time:
                    build = build.replace('esp_idf_package(name="package",partitions=[":app",":boot",":data"])', 'esp_idf_package(name="package",partitions=[":app",":boot",":data"],purpose="secure_boot_v1_bootstrap",visibility=["//visibility:public"])')
                (workspace / "BUILD.bazel").write_text(build)
                targets, names = ["//:package"], names + ["data"]
        if options.bootloader_only:
            if not (options.native_image and options.signature_version == 1 and not options.package and not options.ota_only):
                raise ValueError("The standalone native V1 bootloader case excludes application/package demand")
            targets, names = ["//:signed_boot"], ["signed_boot"]
        if options.flash_encryption:
            if not options.package:
                raise ValueError("Encryption probe requires checked package publication")
            defaults = workspace / "sdkconfig.defaults"
            defaults.write_text(defaults.read_text() + 'CONFIG_SECURE_FLASH_ENC_ENABLED=y\nCONFIG_SECURE_FLASH_ENCRYPTION_MODE_DEVELOPMENT=y\nCONFIG_PARTITION_TABLE_OFFSET=0x10000\nCONFIG_NVS_ENCRYPTION=y\nCONFIG_NVS_SEC_KEY_PROTECT_USING_FLASH_ENC=y\n')
            csv = workspace / "partitions.csv"
            csv.write_text(csv.read_text().replace('0x9000,0x6000', '0x11000,0x6000').replace('0xf000,0x2000', '0x17000,0x2000').replace('factory,app', 'nvs_keys,data,nvs_keys,0x19000,0x1000,\nfactory,app').replace('0x320000,0x10000,', '0x320000,0x10000,encrypted'))
        original_payload = payload.read_bytes()
        key = workspace / "private.pem"
        esp_idf_secure(["generate-signing-key", "--version", str(options.signature_version), str(key)])
        original_key = key.read_bytes()
        extra_keys = [workspace / ("private-" + str(index) + ".pem") for index in range(1, options.signer_count)]
        original_extra_keys = []
        if extra_keys:
            if not options.native_image or options.signature_version != 2:
                raise ValueError("The multi-signer native fixture requires V2 executable images")
            build = workspace / "BUILD.bazel"
            labels = [":release"] + [":release_" + str(index) for index in range(1, options.signer_count)]
            text = build.read_text()
            text = "\n".join(line.replace('signing_keys=[":release"]', "signing_keys=" + json.dumps(labels)) if line.startswith("esp_idf_image(") else line for line in text.splitlines()) + "\n"
            for index, extra in enumerate(extra_keys, 1):
                esp_idf_secure(["generate-signing-key", "--version", "2", str(extra)])
                original_extra_keys.append(extra.read_bytes())
                text += 'esp_idf_signing_key(name="release_' + str(index) + '",sdk="@sdk//:sdk",key=' + json.dumps(extra.name) + ',version=2,logical_name=' + json.dumps(extra.name) + ')\n'
            if options.package:
                text = text.replace('partitions=[":app",":boot",":data"])', 'partitions=[":app",":boot",":data"],trusted_signing_keys=' + json.dumps(labels) + ')')
            build.write_text(text)
        command = [esp_idf_bazel(), "--nohome_rc", "--nosystem_rc", "--output_base=" + str(root / "output")]
        flags = ["--jobs=" + str(options.jobs), "--noshow_progress", "--@rules_esp_idf//:chip=" + options.chip,
                 ("--output_groups=+esp_idf_signature_evidence" if options.native_image else "--output_groups=esp_idf_binary,esp_idf_signature_evidence"), "--disk_cache=" + (options.disk_cache or str(root / "cache"))]
        if options.repository_cache:
            flags.append("--repository_cache=" + options.repository_cache)
        if options.analysis_only:
            query_flags = [flag for flag in flags if not flag.startswith("--output_groups=")]
            result = subprocess.run(command + ["aquery", "deps(@sdk//tools:provision-v1)", *query_flags, "--output=jsonproto", "--include_artifacts=false"], cwd=workspace, text=True, capture_output=True)
            if result.returncode:
                raise RuntimeError(result.stdout + result.stderr)
            actions = json.loads(result.stdout)["actions"]
            assert not [item for item in actions if item["mnemonic"].startswith("EspIdf")], "Operator depends on productive artifact actions"
            return
        if options.table_only:
            if not (options.native_image and options.signature_version == 1 and options.package):
                raise ValueError("Table-only probe requires the declared native V1 layout fixture")
            esp_idf_table_profile_probe(root, workspace, command, flags, key, {}, [options.table_mode] if options.table_mode else None)
            return
        report, original = {}, None
        stages = ("first", "unchanged", "key", "key_return") + (("extra_key", "extra_key_return") if extra_keys else ()) + (() if options.bootloader_only else ("payload", "payload_return")) + (("data", "data_return") if options.package else ()) + ("replay",)
        if options.first_only:
            stages = ("first", "unchanged")
        for stage in stages:
            if stage == "key":
                key.unlink()
                esp_idf_secure(["generate-signing-key", "--version", str(options.signature_version), str(key)])
            if stage == "key_return":
                key.write_bytes(original_key)
            if stage == "extra_key":
                extra_keys[-1].unlink()
                esp_idf_secure(["generate-signing-key", "--version", "2", str(extra_keys[-1])])
            if stage == "extra_key_return":
                extra_keys[-1].write_bytes(original_extra_keys[-1])
            if stage == "payload":
                payload.write_bytes(("void app_main(void) { volatile int value = 1; (void)value; }\n/* cache probe " + root.name + " */\n").encode() if options.native_image else b"modified release payload\n")
            if stage == "payload_return":
                payload.write_bytes(original_payload)
            if stage == "data":
                (workspace / "data.bin").write_bytes(b"modified signed partition payload\n")
            if stage == "data_return":
                (workspace / "data.bin").write_bytes(b"signed partition payload\n")
            if stage == "replay":
                subprocess.run(command + ["clean"], cwd=workspace, capture_output=True, check=True)
            profile = root / (stage + ".profile.gz")
            result = subprocess.run(command + ["build", *targets, *flags, "--profile=" + str(profile)], cwd=workspace, text=True, capture_output=True)
            if result.returncode:
                raise RuntimeError(result.stdout + result.stderr)
            digest = {}
            probe_public = root / "probe-public.bin"
            probe_keys = [probe_public]
            if options.package or extra_keys:
                esp_idf_secure(["extract-public-key", "--version", str(options.signature_version), "--keyfile", str(key), str(probe_public)])
                for index, extra in enumerate(extra_keys, 1):
                    public = root / ("probe-public-" + str(index) + ".bin")
                    esp_idf_secure(["extract-public-key", "--version", "2", "--keyfile", str(extra), str(public)])
                    probe_keys.append(public)
            for name in names:
                binary = workspace / ("bazel-bin/" + name + "/signed/" + name + ".bin")
                if options.package:
                    filename = {"signed_app": "app.bin", "signed_boot": "boot.bin", "data": "data.bin"}[name]
                    binary = workspace / ("bazel-bin/package/" + filename)
                digest[name] = hashlib.sha256(binary.read_bytes()).hexdigest()
                if options.package:
                    # Cached packages need not materialize intermediate evidence.
                    # Verify their actual public BINs with the SDK and current key.
                    if options.native_image and options.signature_version == 1 and name == "signed_boot" and not options.ota_only:
                        from esptool.bin_image import ESP32FirmwareImage
                        from esptool.targets.esp32 import ESP32ROM
                        # The reflash envelope contains a symmetric digest, not a
                        # public signature. Independently parse its embedded image.
                        data = binary.read_bytes()
                        offset = ESP32ROM.BOOTLOADER_FLASH_OFFSET
                        parsed = ESP32FirmwareImage(io.BytesIO(data[offset:]))
                        assert parsed.segments and len(data) > offset, "Missing native V1 digest envelope"
                    else:
                        for public in probe_keys if name != "data" else [probe_public]:
                            esp_idf_secure(["verify-signature", "--version", str(options.signature_version), "--keyfile", str(public), str(binary)])
                else:
                    evidence = json.loads((workspace / ("bazel-bin/_esp_idf_internal/" + name + "/security/verification.json")).read_text())
                    assert digest[name] == evidence["binary_sha256"]
                    if extra_keys:
                        assert len(evidence["public_keys_sha256"]) == options.signer_count
                        for public in probe_keys:
                            esp_idf_secure(["verify-signature", "--version", "2", "--keyfile", str(public), str(binary)])
                    if options.bootloader_only:
                        from esptool.bin_image import ESP32FirmwareImage
                        from esptool.targets.esp32 import ESP32ROM
                        assert evidence["operation"] == "bootloader-digest"
                        embedded = ESP32FirmwareImage(io.BytesIO(binary.read_bytes()[ESP32ROM.BOOTLOADER_FLASH_OFFSET:]))
                        assert embedded.segments, "Missing SDK-parsed embedded bootloader"
            if options.package:
                manifest = json.loads((workspace / "bazel-bin/package/flasher_args.json").read_text())
                if options.flash_encryption:
                    policy = manifest["flash_encryption"]
                    assert policy["state"] == "plaintext" and policy["scheme"] == "aes-xts", policy
                    assert {"0x20000", "0x320000"}.issubset(policy["encrypt_offsets"]), policy
                if options.signature_version == 1:
                    table_binary = workspace / "bazel-bin/package/partition_table.bin"
                    esp_idf_secure(["verify-signature", "--version", "1", "--keyfile", str(probe_public), str(table_binary)])
                    digest["table"] = hashlib.sha256(table_binary.read_bytes()).hexdigest()
                if options.one_time:
                    from esptool.bin_image import ESP32FirmwareImage
                    boot_binary = workspace / "bazel-bin/package/boot.bin"
                    assert ESP32FirmwareImage(io.BytesIO(boot_binary.read_bytes())).segments
                    assert manifest["security_provisioning"]["workflow"] == "bootstrap"
                    digest["raw_boot"] = hashlib.sha256(boot_binary.read_bytes()).hexdigest()
                assert "0x320000" in manifest["flash_files"] and "0x20000" in manifest["flash_files"], manifest
            processes = esp_idf_local_spawn_mnemonics(profile)
            productive = {name: count for name, count in processes.items() if name.startswith("EspIdf")}
            if original is None:
                original = digest
                artifacts = len(names) + (1 if options.package and options.signature_version == 1 else 0)
                signatures = artifacts + len([name for name in names if name in ("signed_app", "signed_boot")]) * (options.signer_count - 1)
                assert productive.get("EspIdfSign") == signatures and productive.get("EspIdfVerifySignature") == artifacts, productive
                plans = productive.get("EspIdfSecurityPlan", 0)
                assert 0 <= plans <= artifacts if options.disk_cache else plans == artifacts, productive
                if not options.native_image:
                    assert set(productive).issubset({"EspIdfSecurityPlan", "EspIdfSign", "EspIdfVerifySignature"}), productive
            elif stage in ("key", "extra_key", "payload", "data"):
                if stage in ("key", "extra_key", "data") or not options.native_image:
                    image_count = len([name for name in names if name in ("signed_app", "signed_boot")])
                    count = 1 if stage == "data" else image_count if stage == "extra_key" else len(names)
                    signatures = count + (image_count * (options.signer_count - 1) if stage == "key" else 0)
                    table = 1 if stage == "key" and options.package and options.signature_version == 1 else 0
                    expected = {"EspIdfSign": signatures + table, "EspIdfVerifySignature": count + table}
                    if options.package:
                        expected.update(EspIdfPartition=count, EspIdfPackage=1)
                        if options.one_time and stage == "key":
                            expected["EspIdfPartition"] += 1
                        if extra_keys and stage in ("key", "extra_key"):
                            expected["EspIdfExtractPublicKey"] = 1
                    if stage == "data":
                        assert all(digest[name] == original[name] for name in names if name != "data"), digest
                    if stage == "key" and options.native_image and options.signature_version == 1:
                        # V1's derived public File is a legitimate Configure input.
                        # Keep V2's exact isolation budget unchanged above.
                        assert all(productive.get(name) == count for name, count in expected.items()), productive
                        assert productive.get("EspIdfExtractPublicKey") == 1 and productive.get("EspIdfConfigure") == (1 if options.bootloader_only else 2), productive
                    else:
                        assert productive == expected, (stage, productive)
                else:
                    assert productive.get("EspIdfCompile") == 1 and productive.get("EspIdfSign") == options.signer_count and productive.get("EspIdfVerifySignature") == 1, productive
                    assert not productive.get("EspIdfConfigure") and not productive.get("EspIdfSecurityPlan"), productive
                    for name in set(names) - {"signed_app"}:
                        assert digest[name] == original[name]
                assert digest != original
            else:
                assert not productive, (stage, productive)
                assert digest == original, stage
            runners = esp_idf_process_counts(result.stderr)
            if stage == "replay":
                assert runners.get("disk cache hit", 0) > 0, runners
            print(stage, productive, flush=True)
            report[stage] = dict(sha256=digest, processes=processes, runners=runners)
        if options.one_time:
            with (workspace / "BUILD.bazel").open("a") as build:
                build.write('esp_idf_package(name="update_package",partitions=[":app",":data"],purpose="secure_boot_v1_update")\n')
            profile = root / "update-package.profile.gz"
            result = subprocess.run(command + ["build", "//:update_package", *flags, "--profile=" + str(profile)], cwd=workspace, text=True, capture_output=True)
            if result.returncode:
                raise RuntimeError(result.stdout + result.stderr)
            productive = {name: count for name, count in esp_idf_local_spawn_mnemonics(profile).items() if name.startswith("EspIdf")}
            assert productive == {"EspIdfPackage": 1}, productive
            update = json.loads((workspace / "bazel-bin/update_package/flasher_args.json").read_text())
            assert update["security_provisioning"]["workflow"] == "update" and "boot.bin" not in update["flash_files"].values(), update
            for filename in ("app.bin", "partition_table.bin"):
                esp_idf_secure(["verify-signature", "--version", "1", "--keyfile", str(probe_public), str(workspace / "bazel-bin/update_package" / filename)])
            report["update_package"] = dict(processes=productive, workflow="update")
            # Port and package directory are runtime arguments. Neither selection
            # is a Bazel setting or dependency of this standalone SDK command.
            for attempt in ("first", "unchanged"):
                profile = root / ("operator-" + attempt + ".profile.gz")
                result = subprocess.run(command + ["build", "@sdk//tools:provision-v1", *flags,
                    "--profile=" + str(profile)], cwd=workspace, text=True, capture_output=True)
                if result.returncode:
                    raise RuntimeError(result.stdout + result.stderr)
                productive = {name: count for name, count in esp_idf_local_spawn_mnemonics(profile).items() if name.startswith("EspIdf")}
                assert not productive, ("operator demand reached artifact actions", productive)
            report["operator_build"] = dict(status="built-without-running", productive={})
        if options.native_image and options.signature_version == 2:
            build = workspace / "BUILD.bazel"
            lines = build.read_text().splitlines()
            lines = [re.sub(r",signing_keys=\[[^]]*\]", "", line) if line.startswith('esp_idf_image(name="signed_app",') else line for line in lines]
            labels = [":release"] + [":release_" + str(index) for index in range(1, options.signer_count)]
            lines.append('esp_idf_image(name="signing_variant",base=":signed_app",chip=' + json.dumps(options.chip) + ',signing_keys=' + json.dumps(labels) + ')')
            build.write_text("\n".join(lines) + "\n")
            for selection in ("esp_idf_elf", "esp_idf_binary,esp_idf_signature_evidence"):
                profile = root / (selection.split(",")[0] + ".profile.gz")
                selected_flags = [flag for flag in flags if not flag.startswith("--output_groups=")]
                result = subprocess.run(command + ["build", "//:signing_variant", *selected_flags, "--output_groups=" + selection,
                    "--profile=" + str(profile)], cwd=workspace, text=True, capture_output=True)
                if result.returncode:
                    raise RuntimeError(result.stdout + result.stderr)
                productive = {name: count for name, count in esp_idf_local_spawn_mnemonics(profile).items() if name.startswith("EspIdf")}
                if selection == "esp_idf_elf":
                    assert not productive, ("ELF demand reached signing or recompiled the base", productive)
                else:
                    assert productive == {"EspIdfSecurityPlan": 1, "EspIdfSign": options.signer_count, "EspIdfVerifySignature": 1}, productive
                    binary = workspace / "bazel-bin/signing_variant/signed/signing_variant.bin"
                    for index, private in enumerate([key] + extra_keys):
                        public = root / ("variant-public-" + str(index) + ".bin")
                        esp_idf_secure(["extract-public-key", "--version", "2", "--keyfile", str(private), str(public)])
                        esp_idf_secure(["verify-signature", "--version", "2", "--keyfile", str(public), str(binary)])
                report[selection] = dict(processes=productive)
        output = os.environ.get("TEST_UNDECLARED_OUTPUTS_DIR")
        if output:
            Path(output).mkdir(parents=True, exist_ok=True)
            (Path(output) / "security-artifacts.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
        print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", default="6.1")
    parser.add_argument("--signature-version", type=int, choices=(1, 2), default=2)
    parser.add_argument("--signer-count", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--chip", default="esp32c5")
    parser.add_argument("--repository-cache")
    parser.add_argument("--disk-cache")
    parser.add_argument("--native-image", action="store_true")
    parser.add_argument("--package", action="store_true")
    parser.add_argument("--ota-only", action="store_true")
    parser.add_argument("--flash-encryption", action="store_true")
    parser.add_argument("--bootloader-only", action="store_true")
    parser.add_argument("--one-time", action="store_true")
    parser.add_argument("--table-only", action="store_true")
    parser.add_argument("--table-mode", choices=("automatic", "manual", "unsigned"))
    parser.add_argument("--analysis-only", action="store_true")
    parser.add_argument("--first-only", action="store_true")
    esp_idf_security_artifacts_test(parser.parse_args())
