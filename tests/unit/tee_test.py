"""TEE snapshots bind SDK-declared interfaces without discovering other outputs."""

import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from esp_idf.private.importer.inputs import EspIdfInputScopes
from esp_idf.private.importer.ninja import EspIdfPaths
from esp_idf.private.importer.tee import esp_idf_tee_service_roots, esp_idf_tee_snapshot


class EspIdfTeeTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.sdk, self.build = self.root / "sdk", self.root / "build"
        self.parser = self.sdk / "components/esp_tee/scripts/secure_service_yml_parser.py"
        self.parser.parent.mkdir(parents=True)
        self.parser.write_text('OUTPUT_HEADERS = ["wire.h"]\n')
        (self.build / "config").mkdir(parents=True)
        (self.build / "config/sdkconfig.json").write_text(json.dumps(dict(SECURE_ENABLE_TEE=True)))
        self.headers = self.build / "sdk-chosen-directory"
        self.headers.mkdir()
        (self.headers / "wire.h").write_text("int service(int value);\n")
        (self.build / "esp-idf-tee-headers.path").write_text(str(self.headers) + "\n")
        self.session = SimpleNamespace(config=dict(tee=dict(mode="application")), build=self.build,
            source=self.root / "app", roots={"$IDF": self.sdk}, paths=EspIdfPaths({"$GEN": self.build}))

    def test_only_sdk_declared_interfaces_are_snapshots_and_unknown_inputs_fail(self):
        (self.headers / "stray.h").write_text("unregistered Configure output\n")
        esp_idf_tee_snapshot(self.session)
        self.assertEqual(list(self.session.paths.configure_files), ["$GEN/sdk-chosen-directory/wire.h"])
        scopes = EspIdfInputScopes(self.session.paths, declared_files=[])
        self.assertEqual(scopes.file(self.headers / "wire.h"), ["$GEN/sdk-chosen-directory/wire.h"])
        with self.assertRaisesRegex(ValueError, "No native producer"):
            scopes.file(self.headers / "stray.h")

    def test_interface_digest_ignores_image_directory_but_binds_header_bytes(self):
        esp_idf_tee_snapshot(self.session)
        original = self.session.paths.tee["interface_sha256"]
        secure = self.build / "secure_service_headers"
        secure.mkdir()
        (secure / "wire.h").write_bytes((self.headers / "wire.h").read_bytes())
        table = self.root / "table.bin"
        table.write_bytes(b"selected SDK table")
        self.session.config["tee"] = dict(mode="secure", partition_table=str(table))
        esp_idf_tee_snapshot(self.session)
        self.assertEqual(original, self.session.paths.tee["interface_sha256"])
        self.assertIn("partition_table_sha256", self.session.paths.tee)
        (secure / "wire.h").write_text("int service(int value, int other);\n")
        esp_idf_tee_snapshot(self.session)
        self.assertNotEqual(original, self.session.paths.tee["interface_sha256"])

    def test_only_explicit_services_in_the_native_link_graph_become_roots(self):
        for original in ([], ["main"]):
            profile = dict(default_roots=list(original), link=["service.a", "unused.a"], sdk_components={
                "service": dict(archive="service.a"), "unused": dict(archive="unused.a"),
                "header_only": dict(archive=None), "available_only": dict(archive="not-linked.a")})
            binding = dict(service_components=["service", "header_only", "available_only"])
            esp_idf_tee_service_roots(profile, binding)
            esp_idf_tee_service_roots(profile, binding)
            self.assertEqual(profile["default_roots"], original + ["service"])

    def test_secure_snapshot_checks_the_final_resolved_libc_choice(self):
        self.session.config["tee"] = dict(mode="secure")
        values = dict(SECURE_ENABLE_TEE=True, SECURE_TEE_LIBC_NEWLIB=True,
                      LIBC_NEWLIB=False, LIBC_PICOLIBC=True)
        (self.build / "config/sdkconfig.json").write_text(json.dumps(values))
        with self.assertRaisesRegex(ValueError, "independently select its SDK secure libc"):
            esp_idf_tee_snapshot(self.session)

    def test_missing_and_escaping_interfaces_and_implicit_tee_bindings_fail(self):
        self.parser.write_text('OUTPUT_HEADERS = ["../outside.h"]\n')
        with self.assertRaisesRegex(ValueError, "output names"):
            esp_idf_tee_snapshot(self.session)
        self.parser.write_text('OUTPUT_HEADERS = ["missing.h"]\n')
        with self.assertRaisesRegex(ValueError, "declared secure service interfaces"):
            esp_idf_tee_snapshot(self.session)
        self.session.config = {}
        with self.assertRaisesRegex(ValueError, "explicit application or secure"):
            esp_idf_tee_snapshot(self.session)


if __name__ == "__main__":
    unittest.main()
