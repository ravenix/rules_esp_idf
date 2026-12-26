"""Placement evidence, explicit package membership and publication invalidation."""

import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from esp_idf.private.common.serialization import esp_idf_digest
from esp_idf.private.runtime import publication, producers


class EspIdfPublicationTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.settings = dict(
            IDF_TARGET="esp32c5", BOOTLOADER_OFFSET_IN_FLASH=8192,
            PARTITION_TABLE_OFFSET=32768, ESPTOOLPY_FLASHSIZE="4MB",
            ESPTOOLPY_FLASHMODE="dio", ESPTOOLPY_FLASHFREQ="80m",
        )
        self.table = dict(
            schema=3, source="$CMAKE_INPUT_0", layout_config={"PARTITION_TABLE_OFFSET": 32768}, sdk_identity="sdk", release="release", settings=self.settings,
            partitions={
                "factory": dict(offset=65536, size=65536, type=0, subtype=0),
                "ota_0": dict(offset=131072, size=65536, type=0, subtype=16),
                "otadata": dict(offset=36864, size=8192, type=1, subtype=0),
                "storage": dict(offset=196608, size=4096, type=1, subtype=64),
                "bootloader": dict(offset=8192, size=24576, type=2, subtype=0),
                "partition_table": dict(offset=32768, size=4096, type=3, subtype=0),
            },
            partitions_sha256="csv", binary_sha256="pending",
        )
        self.write("table.json", self.table)
        self.write("app.json", dict(profiles=dict(build=dict(config_values=dict(self.settings, SECURE_SIGNED_APPS_RSA_SCHEME=True), size_policy=dict(type="app_partition")))))
        self.write("boot.json", dict(profiles=dict(build=dict(config_values=self.settings, size_policy=dict(type="flash_region", offset=8192, limit=24576)))))
        for name in ("app.bin", "boot.bin", "table.bin", "data.bin"):
            (self.root / name).write_bytes(name.encode())
        self.table["binary_sha256"] = publication.esp_idf_file_digest(self.root / "table.bin")
        self.write("table.json", self.table)

    def write(self, name, value):
        publication.esp_idf_write_json(self.root / name, value)

    def native_table(self, parsed, table_size=4096, types=None):
        from contextlib import ExitStack
        stack = ExitStack()
        model = json.loads((self.root / "app.json").read_text())
        model["execution_roots"] = {"$GEN": str(self.root / "configuration"), "$CMAKE_INPUT_0": str(self.root / "partitions.csv")}
        model["profiles"]["build"].update(artifacts=[dict(role="layout", binding="producer", output="$GEN/table.bin", source="$CMAKE_INPUT_0")])
        self.write("app.json", model)
        parser = SimpleNamespace(from_binary=lambda data: parsed)
        module = stack.enter_context(patch.object(publication.tools, "_esp_idf_partition_module", return_value={"PartitionTable": parser, "TYPES": types if types is not None else {"app": 0, "data": 1}, "PARTITION_TABLE_SIZE": table_size}))
        (self.root / "table.bin").write_bytes(b"table")
        return stack

    def partition_binding(self, name, partition="", model=None, security=None):
        source = "boot.bin" if partition == "bootloader" else "app.bin" if model else "data.bin"
        spec = dict(
            table_model=str(self.root / "app.json"), table_binary=str(self.root / "table.bin"),
            sdk_identity="sdk", release="release", compatibility=None, native=None,
            operation="partition", table=str(self.root / "table.json"),
            binary=str(self.root / source),
            validation=str(self.root / (name + ".validation.json")),
            model=str(self.root / model) if model else None,
            name=name, partition=partition,
        )
        if model and spec["model"] != spec["table_model"]:
            check = self.compatibility_spec(model, name)
            publication.esp_idf_publication_action(check)
            spec.update(compatibility=check["output"], native=check["native"])
        if security:
            spec["security"] = security
        publication.esp_idf_publication_action(spec)
        return spec

    def compatibility_spec(self, model="boot.json", name="boot"):
        directory = self.root / (name + "_configuration")
        values = json.loads((self.root / model).read_text())["profiles"]["build"]["config_values"]
        self.write(str(directory.relative_to(self.root) / "config/sdkconfig.json"), values)
        return dict(operation="layout_compatibility", native=str(self.root),
            model=str(self.root / model), directory=str(directory), sdk="sdk",
            sdk_identity="sdk", release="release", table=str(self.root / "table.json"),
            table_binary=str(self.root / "table.bin"), output=str(self.root / (name + ".compatibility.json")))

    def package(self, partitions, native=(), **options):
        spec = dict(operation="package", table=str(self.root / "table.json"), table_binary=str(self.root / "table.bin"), table_name="table", partitions=partitions, native_sources=list(native), native_output=str(self.root / "published/native"), output=str(self.root / "flasher_args.json"), **options)
        publication.esp_idf_publication_action(spec)
        return json.loads(Path(spec["output"]).read_text())

    def test_membership_supports_multiple_apps_and_data_with_automatic_table(self):
        app = self.partition_binding("factory", partition="factory", model="app.json")
        ota = self.partition_binding("ota", partition="ota_0", model="app.json")
        data = self.partition_binding("storage", partition="storage")
        manifest = self.package([data, ota, app])
        self.assertEqual(manifest["flash_files"], {"0x8000": "table.bin", "0x10000": "factory.bin", "0x20000": "ota.bin", "0x30000": "storage.bin"})
        self.assertNotIn("bootloader", manifest)
        self.assertNotIn("partition_table", manifest)
        self.assertNotIn("otadata", manifest)
        original = (self.root / "flasher_args.json").read_bytes()
        self.package([app, data, ota])
        self.assertEqual(original, (self.root / "flasher_args.json").read_bytes())

    def signature_evidence(self, name, source="app.bin", kind="image", public=b"public verification key"):
        key = self.root / (name + ".public.bin")
        key.write_bytes(public)
        proof = dict(schema=1, kind=kind, version=2, scheme="rsa", sdk_identity="sdk", release="release", chip="esp32c5",
                     source_sha256="original", binary_sha256=publication.esp_idf_file_digest(self.root / source),
                     public_key_sha256=publication.esp_idf_file_digest(key))
        self.write(name + ".signature.json", proof)
        return dict(evidence=str(self.root / (name + ".signature.json")), public_key=str(key))

    def test_signed_policy_requires_bound_signature_evidence_and_rechecks_it(self):
        model = json.loads((self.root / "app.json").read_text())
        model["profiles"]["build"]["config_values"]["SECURE_SIGNED_APPS"] = True
        self.write("app.json", model)
        with self.assertRaisesRegex(ValueError, "verified signed image"):
            self.partition_binding("unsigned", partition="factory", model="app.json")
        security = self.signature_evidence("app")
        app = self.partition_binding("signed", partition="factory", model="app.json", security=security)
        validation = json.loads(Path(app["validation"]).read_text())
        self.assertEqual(validation["security_sha256"], publication.esp_idf_file_digest(security["evidence"]))
        self.package([app])
        (self.root / "app.public.bin").write_bytes(b"another public key")
        with self.assertRaisesRegex(ValueError, "Signature evidence"):
            self.package([app])

    def test_package_rejects_mixed_executable_signing_keys(self):
        first = self.signature_evidence("factory")
        second = self.signature_evidence("ota", public=b"other signing key")
        app = self.partition_binding("factory", partition="factory", model="app.json", security=first)
        ota = self.partition_binding("ota", partition="ota_0", model="app.json", security=second)
        with self.assertRaisesRegex(ValueError, "different signing keys"):
            self.package([app, ota])

    def test_required_signed_table_cannot_be_bypassed_by_unsigned_bytes(self):
        self.table["table_signature_required"] = True
        self.write("table.json", self.table)
        app = self.partition_binding("factory", partition="factory", model="app.json")
        with self.assertRaisesRegex(ValueError, "verified signed deployment table"):
            self.package([app])

    def test_explicit_multikey_trust_still_enforces_keys_and_native_capacity(self):
        model = json.loads((self.root / "app.json").read_text())
        model["profiles"]["build"]["config_values"]["SOC_EFUSE_SECURE_BOOT_KEY_DIGESTS"] = 3
        self.write("app.json", model)
        first = self.signature_evidence("factory")
        second = self.signature_evidence("ota", public=b"other signing key")
        app = self.partition_binding("factory", partition="factory", model="app.json", security=first)
        ota = self.partition_binding("ota", partition="ota_0", model="app.json", security=second)
        trust = [dict(public_key=item["public_key"], version=2) for item in (first, second)]
        self.package([app, ota], trusted_keys=trust)
        with self.assertRaisesRegex(ValueError, "trust set"):
            self.package([app, ota], trusted_keys=trust[:1])
        with self.assertRaisesRegex(ValueError, "trust set"):
            self.package([app, ota], trusted_keys=trust + trust[:1])
        model["profiles"]["build"]["config_values"]["SOC_EFUSE_SECURE_BOOT_KEY_DIGESTS"] = 1
        self.write("app.json", model)
        app = self.partition_binding("factory", partition="factory", model="app.json", security=first)
        ota = self.partition_binding("ota", partition="ota_0", model="app.json", security=second)
        with self.assertRaisesRegex(ValueError, "trust set"):
            self.package([app, ota], trusted_keys=trust)

    def test_one_time_bootstrap_and_update_require_distinct_publication_intent(self):
        self.settings["IDF_TARGET"] = "esp32"
        for name in ("app.json", "boot.json"):
            model = json.loads((self.root / name).read_text())
            model["profiles"]["build"]["config_values"].update(self.settings,
                SECURE_BOOT_V1_ENABLED=True, SECURE_BOOTLOADER_ONE_TIME_FLASH=True,
                SECURE_SIGNED_APPS=True, SECURE_SIGNED_APPS_ECDSA_SCHEME=True, SECURE_SIGNED_APPS_RSA_SCHEME=False)
            self.write(name, model)
        self.table["layout_config"] = publication._esp_idf_layout_settings(model["profiles"]["build"]["config_values"])[1]
        self.table["table_signature_required"] = True
        self.write("table.json", self.table)
        app_security = self.signature_evidence("app")
        table_security = self.signature_evidence("table", source="table.bin", kind="table")
        signed = self.root / "signed-table.bin"
        signed.write_bytes((self.root / "table.bin").read_bytes() + b"unit signature placeholder")
        for security in (app_security, table_security):
            proof = json.loads(Path(security["evidence"]).read_text())
            proof.update(version=1, scheme="ecdsa", chip="esp32")
            if security is table_security:
                proof.update(source_sha256=self.table["binary_sha256"], binary_sha256=publication.esp_idf_file_digest(signed))
            publication.esp_idf_write_json(security["evidence"], proof)
        app = self.partition_binding("factory", partition="factory", model="app.json", security=app_security)
        boot = self.partition_binding("boot", partition="bootloader", model="boot.json")
        boot["native_public_key"] = app_security["public_key"]
        options = dict(deployment_table=str(signed), table_security=table_security, python_metadata="fixture")
        with self.assertRaisesRegex(ValueError, "explicit bootstrap/update"):
            self.package([app, boot], **options)
        with self.assertRaisesRegex(ValueError, "requires a bootloader"):
            self.package([app], purpose="secure_boot_v1_bootstrap", **options)
        with self.assertRaisesRegex(ValueError, "SDK Python provenance"):
            self.package([app, boot], purpose="secure_boot_v1_bootstrap", **dict(options, python_metadata=None))
        bootstrap = self.package([app, boot], purpose="secure_boot_v1_bootstrap", **options)
        self.assertEqual(bootstrap["security_provisioning"]["workflow"], "bootstrap")
        missing = dict(boot, native_public_key=None)
        with self.assertRaisesRegex(ValueError, "native public verification binding"):
            self.package([app, missing], purpose="secure_boot_v1_bootstrap", **options)
        other = self.root / "other-boot-public.bin"
        other.write_bytes(b"another native verification key")
        with self.assertRaisesRegex(ValueError, "different signing keys"):
            self.package([app, dict(boot, native_public_key=str(other))], purpose="secure_boot_v1_bootstrap", **options)
        with self.assertRaisesRegex(ValueError, "must not replace"):
            self.package([app, boot], purpose="secure_boot_v1_update", **options)
        update = self.package([app], purpose="secure_boot_v1_update", **options)
        self.assertEqual(update["security_provisioning"]["workflow"], "update")

    def test_publication_rechecks_sdk_signature_scheme_and_curve(self):
        security = self.signature_evidence("app")
        model = json.loads((self.root / "app.json").read_text())
        values = model["profiles"]["build"]["config_values"]
        values.update(SECURE_SIGNED_APPS_RSA_SCHEME=False,
                      SECURE_SIGNED_APPS_ECDSA_V2_SCHEME=True,
                      SECURE_BOOT_ECDSA_KEY_LEN_256_BITS=True)
        self.write("app.json", model)
        with self.assertRaisesRegex(ValueError, "Signature scheme"):
            self.partition_binding("app", partition="factory", model="app.json", security=security)
        proof = json.loads(Path(security["evidence"]).read_text())
        proof.update(scheme="ecdsa", key_bits=384)
        self.write("app.signature.json", proof)
        with self.assertRaisesRegex(ValueError, "Signature curve"):
            self.partition_binding("app", partition="factory", model="app.json", security=security)
        proof["key_bits"] = 256
        self.write("app.signature.json", proof)
        self.partition_binding("app", partition="factory", model="app.json", security=security)

    def test_signed_data_evidence_preserves_final_partition_bounds(self):
        security = self.signature_evidence("storage", source="data.bin", kind="data")
        data = self.partition_binding("signed_storage", partition="storage", security=security)
        self.package([data])
        (self.root / "data.bin").write_bytes(b"x" * (self.table["partitions"]["storage"]["size"] + 1))
        with self.assertRaisesRegex(ValueError, "partition allows"):
            publication.esp_idf_publication_action(data)

    def test_flash_encryption_preserves_plaintext_and_sdk_native_overrides(self):
        values = dict(self.settings, SECURE_FLASH_ENC_ENABLED=True,
                      SECURE_FLASH_ENCRYPTION_MODE_DEVELOPMENT=True,
                      SOC_FLASH_ENCRYPTION_XTS_AES=True, SECURE_FLASH_ENCRYPTION_AES128=True)
        module = dict(TYPES=dict(data=1), SUBTYPES={1: dict(ota=0, nvs_keys=4, tee_ota=144)})
        self.table["flash_encryption"] = publication._esp_idf_flash_encryption(values, self.table["partitions"], module)
        self.table["layout_config"] = publication._esp_idf_layout_settings(values)[1]
        self.write("table.json", self.table)
        self.write("app.json", dict(profiles=dict(build=dict(config_values=values, size_policy=dict(type="app_partition")))))
        app = self.partition_binding("app", partition="factory", model="app.json")
        plain = self.partition_binding("storage", partition="storage")
        original = (self.root / "app.bin").read_bytes()
        manifest = self.package([app, plain], [self.native(encrypted=False)])
        self.assertEqual(manifest["flash_encryption"]["encrypt_offsets"], ["0x8000", "0x10000"])
        self.assertEqual(manifest["flash_encryption"]["state"], "plaintext")
        self.assertEqual(original, (self.root / "app.bin").read_bytes())
        manifest = self.package([app, plain], [self.native(encrypted=True)])
        self.assertIn("0x9000", manifest["flash_encryption"]["encrypt_offsets"])
        # CSV encrypted is independent of native ALWAYS_PLAINTEXT.
        self.table["partitions"]["storage"]["encrypted"] = True
        policy = publication._esp_idf_flash_encryption(values, self.table["partitions"], module)
        self.assertIn("0x30000", policy["encrypt_offsets"])
        with self.assertRaisesRegex(ValueError, "one SDK-selected"):
            publication._esp_idf_flash_encryption(dict(values, SECURE_FLASH_ENCRYPTION_MODE_RELEASE=True), self.table["partitions"], module)

    def test_v1_digest_envelope_keeps_the_native_bootloader_slot_and_prefix(self):
        from esptool.targets.esp32 import ESP32ROM
        offset = ESP32ROM.BOOTLOADER_FLASH_OFFSET
        settings = dict(self.settings, IDF_TARGET="esp32", BOOTLOADER_OFFSET_IN_FLASH=offset)
        values = dict(settings, IDF_TARGET_ESP32=True, SECURE_SIGNED_APPS_ECDSA_SCHEME=True,
                      SECURE_BOOTLOADER_REFLASHABLE=True)
        self.table["settings"] = settings
        self.table["layout_config"] = publication._esp_idf_layout_settings(values)[1]
        self.table["partitions"]["bootloader"].update(offset=offset, size=settings["PARTITION_TABLE_OFFSET"] - offset)
        self.write("table.json", self.table)
        model = dict(profiles=dict(build=dict(config_values=values, size_policy=dict(type="flash_region", offset=offset, limit=settings["PARTITION_TABLE_OFFSET"] - offset))))
        self.write("boot.json", model)
        security = self.signature_evidence("boot", source="boot.bin")
        proof = json.loads(Path(security["evidence"]).read_text())
        proof.update(version=1, scheme="ecdsa", chip="esp32", operation="bootloader-digest")
        self.write("boot.signature.json", proof)
        boot = self.partition_binding("boot", partition="bootloader", model="boot.json", security=security)
        evidence = json.loads(Path(boot["validation"]).read_text())
        self.assertEqual((evidence["offset"], evidence["limit"]), (0, settings["PARTITION_TABLE_OFFSET"]))
        self.assertEqual(self.package([boot])["flash_files"]["0x0"], "boot.bin")

    def test_disabled_tee_symbols_do_not_change_existing_layout_evidence(self):
        baseline = publication._esp_idf_layout_settings(self.settings)
        self.assertEqual(baseline, publication._esp_idf_layout_settings(dict(
            self.settings, SECURE_ENABLE_TEE=False, SECURE_TEE_IRAM_SIZE=0xC000)))
        enabled = publication._esp_idf_layout_settings(dict(self.settings, SECURE_ENABLE_TEE=True))
        self.assertNotEqual(baseline, enabled)

    def test_tee_placement_requires_native_policy_and_the_configured_table_digest(self):
        values = dict(self.settings, SECURE_ENABLE_TEE=True)
        self.table["layout_config"] = publication._esp_idf_layout_settings(values)[1]
        # Synthetic SDK-resolved TEE subtype; production obtains it from SUBTYPES.
        self.table["partitions"]["tee_0"] = dict(offset=262144, size=65536, type=0, subtype=48, executable_kind="tee", tee_slot="tee_0")
        self.table["tee_interface_sha256"] = esp_idf_digest({"service.h": "declared interface"})
        self.write("table.json", self.table)
        profile = dict(config_values=values, size_policy=dict(type="tee_partition", subtype="tee_0"),
                       tee=dict(mode="secure", partition_table_sha256=self.table["binary_sha256"], interface_sha256=self.table["tee_interface_sha256"]))
        self.write("tee.json", dict(profiles=dict(build=profile)))
        tee = self.partition_binding("tee", partition="tee_0", model="tee.json")
        self.package([tee])
        profile["tee"]["interface_sha256"] = "different service interface"
        self.write("tee.json", dict(profiles=dict(build=profile)))
        with self.assertRaisesRegex(ValueError, "interfaces differ"):
            self.partition_binding("wrong_interface", partition="tee_0", model="tee.json")
        profile["tee"].pop("interface_sha256")
        self.write("tee.json", dict(profiles=dict(build=profile)))
        with self.assertRaisesRegex(ValueError, "interfaces differ"):
            self.partition_binding("missing_interface", partition="tee_0", model="tee.json")
        profile["tee"]["interface_sha256"] = self.table["tee_interface_sha256"]
        self.write("tee.json", dict(profiles=dict(build=profile)))
        with self.assertRaisesRegex(ValueError, "typed TEE"):
            self.partition_binding("wrong_tee", partition="factory", model="tee.json")
        with self.assertRaisesRegex(ValueError, "typed image"):
            self.partition_binding("untyped_tee", partition="tee_0")
        profile["tee"]["partition_table_sha256"] = "different table"
        self.write("tee.json", dict(profiles=dict(build=profile)))
        with self.assertRaisesRegex(ValueError, "configured with another"):
            self.partition_binding("stale_tee", partition="tee_0", model="tee.json")

    def test_secondary_tee_placement_preserves_the_native_primary_size_check(self):
        values = dict(self.settings, SECURE_ENABLE_TEE=True)
        self.table["layout_config"] = publication._esp_idf_layout_settings(values)[1]
        # Synthetic SDK enums; the primary reference is intentionally smaller
        # than this test's payload to distinguish it from the selected slot.
        self.table["partitions"].update(
            tee_0=dict(offset=262144, size=1, type=0, subtype=48, executable_kind="tee", tee_slot="tee_0"),
            tee_1=dict(offset=327680, size=65536, type=0, subtype=49, executable_kind="tee", tee_slot="tee_1"))
        interface = esp_idf_digest({"service.h": "declared interface"})
        self.table["tee_interface_sha256"] = interface
        self.write("table.json", self.table)
        self.write("tee.json", dict(profiles=dict(build=dict(config_values=values,
            size_policy=dict(type="tee_partition", subtype="tee_0"),
            tee=dict(mode="secure", interface_sha256=interface, partition_table_sha256=self.table["binary_sha256"])))))
        with self.assertRaisesRegex(ValueError, "partition allows"):
            self.partition_binding("secondary", partition="tee_1", model="tee.json")

    def test_partition_names_do_not_override_manifest_fields(self):
        self.table["partitions"]["flash_files"] = self.table["partitions"].pop("storage")
        self.write("table.json", self.table)
        data = self.partition_binding("data", partition="flash_files")
        self.assertEqual(self.package([data])["flash_files"], {"0x8000": "table.bin", "0x30000": "data.bin"})

    def test_bootloader_is_named_and_primary_table_is_automatic(self):
        boot = self.partition_binding("bootloader", partition="bootloader", model="boot.json")
        self.assertEqual(self.package([boot])["flash_files"], {"0x2000": "bootloader.bin", "0x8000": "table.bin"})
        with self.assertRaisesRegex(ValueError, "automatically"):
            self.partition_binding("manual_table", partition="partition_table")
        with self.assertRaisesRegex(ValueError, "typed image"):
            self.partition_binding("untyped_boot", partition="bootloader")

    def test_package_rechecks_binary_model_layout_and_filename_evidence(self):
        app = self.partition_binding("factory", partition="factory", model="app.json")
        self.package([app])
        for name in ("app.bin", "app.json", "table.json"):
            path = self.root / name
            original = path.read_bytes()
            if name.endswith(".json"):
                value = json.loads(original)
                value["extra"] = "changed"
                self.write(name, value)
            else:
                path.write_bytes(original + b"changed")
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "validation does not match"):
                self.package([app])
            path.write_bytes(original)
        with self.assertRaisesRegex(ValueError, "validation does not match"):
            self.package([dict(app, name="other")])

    def test_wrong_type_missing_selection_and_size_fail_before_publication(self):
        for partition in ("storage", "missing", ""):
            with self.subTest(partition=partition), self.assertRaises(ValueError):
                self.partition_binding("invalid", partition=partition, model="app.json")
            self.assertFalse((self.root / "invalid.validation.json").exists())
        with self.assertRaisesRegex(ValueError, "typed image"):
            self.partition_binding("raw_application", partition="factory")
        (self.root / "app.bin").write_bytes(b"x" * 65537)
        with self.assertRaisesRegex(ValueError, "allows 1..65536"):
            self.partition_binding("large", partition="factory", model="app.json")
        self.assertFalse((self.root / "large.validation.json").exists())

    def test_ram_image_rejects_layout_compatibility_with_optional_flash_settings(self):
        for values in (self.settings, {"IDF_TARGET": "esp32c5"}):
            self.write("ram.json", dict(profiles=dict(build=dict(
                config_values=dict(values, APP_BUILD_TYPE_RAM=True),
                size_policy=dict(type="ram_application"),
            ))))
            spec = self.compatibility_spec("ram.json", "ram")
            with self.subTest(values=values, operation="layout_compatibility"):
                with self.assertRaisesRegex(ValueError, "RAM application has no flash partition placement"):
                    publication.esp_idf_publication_action(spec)
                self.assertFalse(Path(spec["output"]).exists())
            with self.subTest(values=values), self.assertRaisesRegex(
                ValueError, "RAM application has no flash partition placement"
            ):
                self.partition_binding("ram", partition="factory", model="ram.json")
            self.assertFalse((self.root / "ram.validation.json").exists())

    def test_ram_image_rejects_placement_before_layout_compatibility(self):
        self.write("ram.json", dict(profiles=dict(build=dict(
            config_values={"IDF_TARGET": "esp32c5", "APP_BUILD_TYPE_RAM": True},
            size_policy=dict(type="ram_application"),
        ))))
        for table_model in ("ram.json", "app.json"):
            spec = dict(operation="partition", model=str(self.root / "ram.json"),
                table_model=str(self.root / table_model), table=str(self.root / "table.json"),
                table_binary=str(self.root / "table.bin"), binary=str(self.root / "app.bin"),
                partition="factory", name="ram", compatibility=None,
                validation=str(self.root / "ram.validation.json"))
            with self.subTest(table_model=table_model), self.assertRaisesRegex(
                ValueError, "RAM application has no flash partition placement"
            ):
                publication.esp_idf_publication_action(spec)

    def test_package_rejects_a_model_changed_from_flash_to_ram(self):
        app = self.partition_binding("factory", partition="factory", model="app.json")
        self.write("app.json", dict(profiles=dict(build=dict(
            config_values={"IDF_TARGET": "esp32c5", "APP_BUILD_TYPE_RAM": True},
            size_policy=dict(type="ram_application"),
        ))))
        with self.assertRaisesRegex(ValueError, "RAM application has no flash partition placement"):
            self.package([app])
        self.assertFalse((self.root / "flasher_args.json").exists())

    def test_policy_settings_duplicate_and_overlapping_regions_are_rejected(self):
        changed = copy.deepcopy(self.settings)
        changed["ESPTOOLPY_FLASHMODE"] = "qio"
        self.write("other.json", dict(profiles=dict(build=dict(config_values=changed, size_policy=dict(type="app_partition")))))
        with self.assertRaisesRegex(ValueError, "selected layout differ"):
            self.partition_binding("other", partition="factory", model="other.json")
        self.write("wrong_boot.json", dict(profiles=dict(build=dict(config_values=self.settings, size_policy=dict(type="flash_region", offset=4096, limit=24576)))))
        with self.assertRaisesRegex(ValueError, "fixed flash placement"):
            self.partition_binding("wrong_boot", partition="bootloader", model="wrong_boot.json")
        app = self.partition_binding("app", partition="factory", model="app.json")
        with self.assertRaisesRegex(ValueError, "Duplicate package target"):
            self.package([app, app])
        self.table["partitions"]["storage"]["offset"] = 65537
        self.write("table.json", self.table)
        app = self.partition_binding("app", partition="factory", model="app.json")
        storage = self.partition_binding("storage", partition="storage")
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            self.package([app, storage])

    def native(self, name="native", **changes):
        directory = self.root / name
        directory.mkdir(exist_ok=True)
        (directory / "native-output.bin").write_bytes(b"n" * 8192)
        artifact = dict(name="otadata", binding="producer", role="flash", validation=dict(size="exact", types=[1], subtypes=[0]), output="$GEN/native-output.bin", offset=36864, encrypted=False)
        artifact.update(changes)
        self.write(name + "/index.json", dict(schema=2, artifacts=[artifact]))
        return dict(directory=str(directory), table=str(self.root / "table.json"), table_binary=str(self.root / "table.bin"))

    def test_native_ota_is_automatic_and_independent_of_partition_order(self):
        app = self.partition_binding("factory", partition="factory", model="app.json")
        boot = self.partition_binding("boot", partition="bootloader", model="boot.json")
        native = self.native()
        manifest = self.package([boot, app], [native])
        self.assertEqual(manifest["flash_files"]["0x9000"], "native/native-output.bin")
        self.assertEqual((self.root / "published/native/native-output.bin").read_bytes(), b"n" * 8192)
        self.assertEqual(self.package([app, boot], [native]), manifest)
        self.assertEqual(self.package([boot, app], [native, self.native("same")]), manifest)

    def test_empty_native_index_publishes_no_placeholder(self):
        directory = self.root / "empty"
        directory.mkdir()
        self.write("empty/index.json", dict(schema=2, artifacts=[]))
        source = dict(directory=str(directory), table=str(self.root / "table.json"), table_binary=str(self.root / "table.bin"))
        app = self.partition_binding("factory", partition="factory", model="app.json")
        manifest = self.package([app], [source])
        self.assertNotIn("0x9000", manifest["flash_files"])
        self.assertEqual(list((self.root / "published/native").iterdir()), [])

    def test_native_publication_accepts_bazel_staged_input_symlinks(self):
        app = self.partition_binding("factory", partition="factory", model="app.json")
        source = self.native()
        staged = self.root / "sandbox/native"
        staged.mkdir(parents=True)
        for file in Path(source["directory"]).iterdir():
            (staged / file.name).symlink_to(file)
        manifest = self.package([app], [dict(source, directory=str(staged))])
        self.assertEqual(manifest["flash_files"]["0x9000"], "native/native-output.bin")
        self.assertEqual((self.root / "published/native/native-output.bin").read_bytes(), b"n" * 8192)

    def test_arbitrary_native_data_artifacts_use_generic_bounded_contracts(self):
        app = self.partition_binding("factory", partition="factory", model="app.json")
        source = self.native(name="filesystem", offset=196608, validation=dict(size="bounded", types=[1]))
        (self.root / "filesystem/native-output.bin").write_bytes(b"filesystem")
        manifest = self.package([app], [source])
        self.assertEqual(manifest["flash_files"]["0x30000"], "native/native-output.bin")

    def test_native_conflicts_with_explicit_partition_or_different_native_bytes(self):
        app = self.partition_binding("factory", partition="factory", model="app.json")
        explicit = self.partition_binding("explicit", partition="otadata")
        first, second = self.native(), self.native("other")
        with self.assertRaisesRegex(ValueError, "conflicts with an explicit"):
            self.package([app, explicit], [first])
        (self.root / "other/native-output.bin").write_bytes(b"o" * 8192)
        with self.assertRaisesRegex(ValueError, "Conflicting native artifacts"):
            self.package([app], [first, second])

    def test_native_metadata_layout_size_and_encryption_are_validated(self):
        app = self.partition_binding("factory", partition="factory", model="app.json")
        for changes, error in [
            (dict(offset=196608), "compatible partition"),
            (dict(encrypted=True), "Encrypted native"),
            (dict(output="$GEN/../outside.bin"), "Invalid native"),
            (dict(validation=dict(size="unsupported", types=[1])), "Unsupported native"),
        ]:
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, error):
                self.package([app], [self.native(**changes)])
        source = self.native()
        (self.root / "native/native-output.bin").write_bytes(b"small")
        with self.assertRaisesRegex(ValueError, "size violates"):
            self.package([app], [source])
        self.write("foreign.json", dict(self.table, sdk_identity="foreign"))
        with self.assertRaisesRegex(ValueError, "incompatible resolved"):
            self.package([app], [dict(source, table=str(self.root / "foreign.json"))])

    def test_table_records_actual_csv_and_synthesizes_primary_partitions_without_rewriting_csv(self):
        config = self.root / "configuration/config"
        config.mkdir(parents=True)
        self.write("configuration/config/sdkconfig.json", self.settings)
        (self.root / "partitions.csv").write_text("factory,app,factory,0x10000,64K\n")
        table = [SimpleNamespace(name="factory", offset=65536, size=65536, type=0, subtype=0, encrypted=False)]
        spec = dict(operation="table", native=str(self.root), sdk="sdk", sdk_identity="sdk", release="release", model=str(self.root / "app.json"), directory=str(config.parent), cmake="cmake", output=str(self.root / "actual.json"), binary_output=str(self.root / "generated.bin"))
        with self.native_table(table):
            publication.esp_idf_publication_action(spec)
        value = json.loads((self.root / "actual.json").read_text())
        self.assertEqual(value["partitions_sha256"], publication.esp_idf_file_digest(self.root / "partitions.csv"))
        self.assertEqual(value["settings"], self.settings)
        self.assertEqual(value["partitions"]["bootloader"]["offset"], 8192)
        self.assertEqual(value["partitions"]["partition_table"]["offset"], 32768)
        self.assertNotIn("model_sha256", value)
        self.assertEqual((self.root / "partitions.csv").read_text(), "factory,app,factory,0x10000,64K\n")
        # A selected SDK's table geometry must change the descriptor, without
        # changing the CSV or silently substituting our former 4 KiB literal.
        with self.native_table(table, table_size=8192, types={"app": 0, "data": 1, "bootloader": 2, "partition_table": 3}):
            publication.esp_idf_publication_action(spec)
        self.assertEqual(json.loads((self.root / "actual.json").read_text())["partitions"]["partition_table"]["size"], 8192)
        for size in (0, -1, "4096", True):
            with self.native_table(table, table_size=size), self.assertRaisesRegex(ValueError, "Invalid SDK partition-table size"):
                publication.esp_idf_publication_action(spec)
        with self.native_table(table, types={"bootloader": 7}), self.assertRaisesRegex(ValueError, "descriptor wire format"):
            publication.esp_idf_publication_action(spec)

    def test_package_rejects_foreign_resolved_table_and_corrupt_table_binary(self):
        app = self.partition_binding("app", partition="factory", model="app.json")
        other = dict(self.table, settings=dict(self.settings, IDF_TARGET="esp32s3"))
        self.write("other_table.json", other)
        with self.assertRaisesRegex(ValueError, "incompatible resolved"):
            self.package([dict(app, table=str(self.root / "other_table.json"))])
        (self.root / "table.bin").write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "does not match its descriptor"):
            self.package([app])

    def test_aliases_and_target_name_collisions_cannot_duplicate_package_bytes(self):
        self.table["partitions"]["primary_stage2"] = self.table["partitions"]["bootloader"]
        self.write("table.json", self.table)
        first = self.partition_binding("stage2", partition="bootloader", model="boot.json")
        alias = self.partition_binding("alias", partition="primary_stage2", model="boot.json")
        with self.assertRaisesRegex(ValueError, "Duplicate package target"):
            self.package([first, alias])
        app = self.partition_binding("table", partition="factory", model="app.json")
        with self.assertRaisesRegex(ValueError, "reserved package filename"):
            self.package([app])

    def test_explicit_and_implicit_primary_partitions_resolve_to_the_same_contract(self):
        config = self.root / "configuration/config"
        config.mkdir(parents=True)
        self.write("configuration/config/sdkconfig.json", self.settings)
        csv = self.root / "partitions.csv"
        csv.write_text("factory,app,factory,0x10000,64K\n")
        app = SimpleNamespace(name="factory", offset=65536, size=65536, type=0, subtype=0, encrypted=False)
        spec = dict(operation="table", native=str(self.root), sdk="sdk", sdk_identity="sdk", release="release",
            model=str(self.root / "app.json"), directory=str(config.parent), cmake="cmake", output=str(self.root / "resolved.json"), binary_output=str(self.root / "generated.bin"))
        snapshots = []
        for explicit in (False, True):
            parsed = [app]
            if explicit:
                parsed += [SimpleNamespace(name=name, encrypted=False, **{key:value for key,value in self.table["partitions"][name].items() if key != "encrypted"}) for name in ("bootloader", "partition_table")]
            with self.native_table(parsed):
                publication.esp_idf_publication_action(spec)
            snapshots.append((self.root / "resolved.json").read_bytes())
        self.assertEqual(*snapshots)
        # Unrelated model metadata must not alter table semantic identity.
        model = json.loads((self.root / "app.json").read_text())
        model["project_name"] = "renamed application"
        self.write("app.json", model)
        with self.native_table([app]):
            publication.esp_idf_publication_action(spec)
        self.assertEqual(snapshots[0], (self.root / "resolved.json").read_bytes())

    def test_reserved_primary_csv_names_are_rejected(self):
        config = self.root / "configuration/config"
        config.mkdir(parents=True)
        self.write("configuration/config/sdkconfig.json", self.settings)
        (self.root / "partitions.csv").write_text("bootloader,data,nvs,0x10000,4K\n")
        parsed = [SimpleNamespace(name="bootloader", offset=65536, size=4096, type=1, subtype=2, encrypted=False)]
        spec = dict(operation="table", native=str(self.root), sdk="sdk", model=str(self.root / "app.json"), directory=str(config.parent), cmake="cmake", binary_output=str(self.root / "generated.bin"))
        with self.native_table(parsed), self.assertRaisesRegex(ValueError, "Reserved primary"):
            publication.esp_idf_publication_action(spec)

    def test_non_os_layout_emits_only_compatibility_evidence(self):
        spec = self.compatibility_spec()
        original = {name: (self.root / name).read_bytes() for name in ("table.json", "table.bin")}
        publication.esp_idf_publication_action(spec)
        evidence = json.loads(Path(spec["output"]).read_text())
        self.assertEqual(evidence["mode"], "constraints")
        self.assertIsNone(evidence["native_binary_sha256"])
        self.assertEqual(evidence["table_binary_sha256"], self.table["binary_sha256"])
        for name, data in original.items():
            self.assertEqual((self.root / name).read_bytes(), data)
        self.assertEqual(list(self.root.glob("*.compatibility.*")), [Path(spec["output"])])
        self.assertFalse((self.root / "boot_configuration/partition_table.bin").exists())
        with self.assertRaisesRegex(ValueError, "no native partition-table producer"):
            publication.esp_idf_publication_action(dict(spec, operation="table"))

    def test_compatibility_rejects_sdk_chip_layout_and_security_mismatches(self):
        spec = self.compatibility_spec()
        for changes in (dict(sdk_identity="foreign"), dict(release="foreign")):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "selected layout differ"):
                publication.esp_idf_publication_action(dict(spec, **changes))
        original = json.loads((self.root / "boot.json").read_text())
        for changes in (dict(IDF_TARGET="other"), dict(PARTITION_TABLE_OFFSET=40960),
                        dict(SECURE_BOOT=True), dict(BOOTLOADER_RECOVERY_ENABLE=True),
                        dict(PARTITION_TABLE_MD5=False), dict(PARTITION_TABLE_OTA_OFFSET=40960)):
            model = copy.deepcopy(original)
            model["profiles"]["build"]["config_values"].update(changes)
            self.write("boot.json", model)
            check = self.compatibility_spec()
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "selected layout differ"):
                publication.esp_idf_publication_action(check)
        self.write("boot.json", original)
        spec = self.compatibility_spec()
        (self.root / "table.bin").write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "binary differs"):
            publication.esp_idf_publication_action(spec)

    def test_bootloader_shared_custom_csv_defaults_do_not_require_a_csv_input(self):
        csv = self.root / "partitions.csv"
        values = dict(self.settings, PARTITION_TABLE_CUSTOM=True,
                      PARTITION_TABLE_CUSTOM_FILENAME="partitions.csv", PARTITION_TABLE_FILENAME="partitions.csv")
        model = json.loads((self.root / "boot.json").read_text())
        model["profiles"]["build"]["config_values"] = values
        model["cmake_resources"] = {}
        self.write("boot.json", model)
        self.table.update(source=str(csv), partitions_sha256="selected-table-csv",
                          layout_config=publication._esp_idf_layout_settings(values)[1])
        self.write("table.json", self.table)
        spec = self.compatibility_spec()
        publication.esp_idf_publication_action(spec)
        self.assertFalse(csv.exists())
        original = Path(spec["output"]).read_bytes()
        csv.write_text("changed")
        publication.esp_idf_publication_action(spec)
        self.assertEqual(Path(spec["output"]).read_bytes(), original)
        # Different source choices do not alter a bootloader's flash contract.
        model["profiles"]["build"]["config_values"].update(
            PARTITION_TABLE_CUSTOM=False, PARTITION_TABLE_CUSTOM_FILENAME="unused.csv",
            PARTITION_TABLE_FILENAME="partitions_singleapp.csv", PARTITION_TABLE_SINGLE_APP=True)
        self.write("boot.json", model)
        spec = self.compatibility_spec()
        publication.esp_idf_publication_action(spec)
        self.partition_binding("boot", partition="bootloader", model="boot.json")

    def test_partition_checks_share_original_binary_without_creating_image_copies(self):
        original = (self.root / "app.bin").read_bytes()
        first = self.partition_binding("factory", partition="factory", model="app.json")
        second = self.partition_binding("ota", partition="ota_0", model="app.json")
        self.assertEqual(first["binary"], second["binary"])
        self.assertEqual(Path(first["binary"]), self.root / "app.bin")
        self.assertEqual((self.root / "app.bin").read_bytes(), original)
        self.assertEqual(sorted(path.name for path in self.root.glob("*.bin")),
                         ["app.bin", "boot.bin", "data.bin", "table.bin"])
        self.assertTrue(Path(first["validation"]).is_file())
        self.assertTrue(Path(second["validation"]).is_file())

    def test_single_ota_partition_package_needs_no_bootloader(self):
        ota = self.partition_binding("ota", partition="ota_0", model="app.json")
        manifest = self.package([ota])
        self.assertEqual(manifest["flash_files"], {"0x8000": "table.bin", "0x20000": "ota.bin"})
        with self.assertRaisesRegex(ValueError, "validation does not match"):
            self.package([dict(ota, partition="factory")])

    def test_package_rechecks_compatibility_model_and_evidence(self):
        boot = self.partition_binding("boot", partition="bootloader", model="boot.json")
        self.package([boot])
        path = Path(boot["compatibility"])
        original = path.read_bytes()
        self.write(path, dict(json.loads(original), model_sha256="stale"))
        with self.assertRaisesRegex(ValueError, "Layout compatibility does not match"):
            self.package([boot])
        path.write_bytes(original)
        with self.assertRaisesRegex(ValueError, "explicit layout compatibility"):
            self.package([dict(boot, compatibility=None)])
        model = json.loads((self.root / "boot.json").read_text())
        model["project_name"] = "changed"
        self.write("boot.json", model)
        with self.assertRaisesRegex(ValueError, "Layout compatibility does not match"):
            self.package([boot])

    def test_native_compatibility_checks_actual_table_and_rechecks_native_bytes(self):
        self.write("configuration/config/sdkconfig.json", self.settings)
        (self.root / "partitions.csv").write_text("factory,app,factory,0x10000,64K\n")
        parsed = [SimpleNamespace(name="factory", offset=65536, size=65536, type=0, subtype=0, encrypted=False)]
        with self.native_table(parsed):
            table_spec = dict(operation="table", native=str(self.root), sdk="sdk", sdk_identity="sdk", release="release",
                model=str(self.root / "app.json"), directory=str(self.root / "configuration"),
                output=str(self.root / "actual.json"), binary_output=str(self.root / "generated.bin"))
            publication.esp_idf_publication_action(table_spec)
            other = json.loads((self.root / "app.json").read_text())
            self.write("other.json", other)
            spec = self.compatibility_spec("other.json", "other")
            spec.update(table=table_spec["output"], table_binary=table_spec["binary_output"])
            publication.esp_idf_publication_action(spec)
            evidence = json.loads(Path(spec["output"]).read_text())
            self.assertEqual(evidence["mode"], "native")
            self.assertEqual(evidence, publication._esp_idf_compatibility_evidence(spec, json.loads(Path(spec["table"]).read_text())))
            # Equal binary bytes cannot replace the explicit CSV provenance check.
            foreign = copy.deepcopy(other)
            foreign["execution_roots"]["$CMAKE_INPUT_0"] = str(self.root / "other.csv")
            (self.root / "other.csv").write_text("different CSV source")
            self.write("other.json", foreign)
            with self.assertRaisesRegex(ValueError, "Image layout differs"):
                publication.esp_idf_publication_action(spec)
            self.write("other.json", other)
            (self.root / "table.bin").write_bytes(b"other native bytes")
            with self.assertRaisesRegex(ValueError, "Image layout differs"):
                publication._esp_idf_compatibility_evidence(spec, json.loads(Path(spec["table"]).read_text()))

    def test_compatibility_rejects_ambiguous_producers_and_model_config_drift(self):
        model = json.loads((self.root / "boot.json").read_text())
        model["profiles"]["build"]["artifacts"] = [dict(role="layout"), dict(role="layout")]
        self.write("boot.json", model)
        spec = self.compatibility_spec()
        with self.assertRaisesRegex(ValueError, "Ambiguous native layout"):
            publication.esp_idf_publication_action(spec)
        model["profiles"]["build"]["artifacts"] = []
        self.write("boot.json", model)
        self.write("boot_configuration/config/sdkconfig.json", dict(self.settings, SECURE_BOOT=True))
        with self.assertRaisesRegex(ValueError, "model and resolved flash configuration differ"):
            publication.esp_idf_publication_action(spec)



if __name__ == "__main__":
    unittest.main()
