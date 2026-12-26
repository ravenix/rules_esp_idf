"""Build independent example copies using only the distributable rules archive."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import signal
import tarfile
import tempfile

from tests.support.paths import esp_idf_bazel


# Origin: Standalone publication examples added for the security/storage API.
# Rationale: Their output contracts contain several binaries rather than one ELF.
ESP_IDF_PUBLICATION_EXAMPLES = (
    "storage/filesystem_images",
    "security/signed_artifacts",
    "security/tee/tee_basic",
    "security/tee/tee_secure_ota",
)


# Origin: Generic examples/esp-idf fixture paths named below.
# Rationale: Declared coverage selection; examples are not discovered from a consumer.
ESP_IDF_EXAMPLES = (
    "get-started/hello_world",
    "storage/nvs/nvs_rw_value",
    "cxx/exceptions",
    "wifi/getting_started/station",
    "protocols/http_server/file_serving",
    "system/ota/native_ota_example",
    "build_system/cmake/multi_config",
    "build_system/cmakev2/features/conditional_component",
    "build_system/cmake/plugins",
) + ESP_IDF_PUBLICATION_EXAMPLES


def esp_idf_example_artifact(project, target, suffix):
    # Intermediate image outputs need not be materialized on a package cache
    # hit. Inspect the byte-preserving placed image published at the top level.
    relative = (
        "package/factory_partition" + suffix
        if target == "image"
        else target + "/*" + suffix
    )
    artifacts = sorted((project / "bazel-out").glob("*/bin/" + relative))
    if len(artifacts) != 1 or not artifacts[0].stat().st_size:
        raise AssertionError("Expected one built artifact: " + target + suffix)
    return artifacts[0]


def esp_idf_example_elf(project, example):
    from elftools.elf.elffile import ELFFile

    with esp_idf_example_artifact(project, "image", ".elf").open("rb") as stream:
        elf = ELFFile(stream)
        symbols = elf.get_section_by_name(".symtab")

        def esp_idf_symbol(name):
            found = symbols.get_symbol_by_name(name)
            if not found:
                raise AssertionError("Missing ELF symbol: " + name)
            return found[0]

        if example.endswith("conditional_component"):
            esp_idf_symbol("math_add")
            esp_idf_symbol("log_info")
        if example.endswith("plugins"):
            start = esp_idf_symbol("_plugins_array_start")["st_value"]
            end = esp_idf_symbol("_plugins_array_end")["st_value"]
            if end - start != 4 * (elf.elfclass // 8):
                raise AssertionError("Expected two retained plugin descriptors")
            for name in [
                "plugin_hello_greet",
                "plugin_nihao_greet",
                "plugin_hello_self_register",
                "plugin_nihao_self_register",
            ]:
                esp_idf_symbol(name)
        assets = (
            [
                ("favicon.ico", "main/favicon.ico", False),
                ("upload_script.html", "main/upload_script.html", False),
            ]
            if example.endswith("file_serving")
            else [("ca_cert.pem", "server_certs/ca_cert.pem", True)]
            if example.endswith("native_ota_example")
            else []
        )
        if assets:
            external = next(
                (project / "bazel-out")
                .resolve()
                .parent.joinpath("external")
                .glob("*+example_sdk_sources")
            )
            for logical, relative, text in assets:
                symbol = re.sub(r"[^a-zA-Z0-9_]", "_", logical)
                start = esp_idf_symbol("_binary_" + symbol + "_start")
                end = esp_idf_symbol("_binary_" + symbol + "_end")
                payload = (external / "examples" / example / relative).read_bytes()
                expected = payload + (b"\0" if text else b"")
                section = elf.get_section(start["st_shndx"])
                offset = start["st_value"] - section["sh_addr"]
                if (
                    end["st_value"] - start["st_value"] != len(expected)
                    or section.data()[offset : offset + len(expected)] != expected
                ):
                    raise AssertionError("Embedded payload differs: " + logical)
                length = esp_idf_symbol(symbol + "_length")
                section = elf.get_section(length["st_shndx"])
                offset = length["st_value"] - section["sh_addr"]
                if int.from_bytes(
                    section.data()[offset : offset + 4],
                    "little" if elf.little_endian else "big",
                ) != len(payload):
                    raise AssertionError("Embedded payload length differs: " + logical)


def esp_idf_example_cache_probe(project, example, run, report):
    """Mutate only private fixture inputs after an explicitly rebound baseline."""
    build_file = project / "BUILD.bazel"
    original_build = build_file.read_text()
    changes = {}
    if example.endswith("file_serving"):
        changes = {
            "examples/" + example + "/main/file_server.c": "application_source.c",
            "examples/" + example + "/main/favicon.ico": "favicon.ico",
        }
    elif example.endswith("plugins"):
        changes = {
            "examples/"
            + example
            + "/components/plugins/linker.lf": "linker_fragment.lf"
        }
    if not changes:
        raise ValueError("Cache probe is supported by file_serving and plugins")
    external = next(
        (project / "bazel-out")
        .resolve()
        .parent.joinpath("external")
        .glob("*+example_sdk_sources")
    )
    content = original_build
    originals = {}
    for source, target in changes.items():
        originals[target] = (external / source).read_bytes()
        (project / target).write_bytes(originals[target])
        content = content.replace("@esp_idf_example_sources//:" + source, target)
    build_file.write_text(content)
    try:
        baseline, _ = run("probe-baseline")
        probes = {}
        nonce = hashlib.sha256(str(project.parent).encode()).hexdigest().encode()
        report["mutation_nonce"] = nonce.decode()
        for target, original in originals.items():
            suffix = (
                b"\0" + nonce
                if target.endswith(".ico")
                else b"\n/* cache probe " + nonce + b" */\n"
                if target.endswith(".c")
                else b"\n# cache probe " + nonce + b"\n"
            )
            (project / target).write_bytes(original + suffix)
            _, records = run("edit-" + target.replace(".", "_"))
            counts = {
                mnemonic: sum(item["mnemonic"] == mnemonic for item in records)
                for mnemonic in {item["mnemonic"] for item in records}
            }
            if counts.get("EspIdfConfigure", 0):
                raise AssertionError(
                    "A native body/resource/fragment edit reconfigured the SDK"
                )
            if target.endswith(".c") and counts.get("EspIdfCompile", 0) != 1:
                raise AssertionError(
                    "Native body edit must compile exactly its unit: " + repr(counts)
                )
            if target.endswith(".ico") and counts.get("EspIdfEmbedData", 0) != 1:
                raise AssertionError(
                    "Resource edit must regenerate exactly its resource: "
                    + repr(counts)
                )
            if target.endswith(".lf") and (
                counts.get("EspIdfCompile", 0) or not counts.get("EspIdfLink", 0)
            ):
                raise AssertionError(
                    "Fragment edit must link without compilation: " + repr(counts)
                )
            (project / target).write_bytes(original)
            restored, returned = run("return-" + target.replace(".", "_"))
            if restored != baseline:
                raise AssertionError("Restored fixture input did not restore the image")
            if any(
                item["mnemonic"] == "EspIdfCompile"
                for item in returned
            ):
                raise AssertionError("Source return executed compiler work")
            probes[target] = counts
        report["cache_probes"] = probes
    finally:
        build_file.write_text(original_build)
        for target in originals:
            (project / target).unlink()


def esp_idf_examples_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--example", choices=ESP_IDF_EXAMPLES, action="append")
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--repository-cache", type=Path)
    parser.add_argument("--report-dir", type=Path)
    parser.add_argument("--disk-cache", type=Path)
    parser.add_argument("--cache-probe", action="store_true")
    parser.add_argument(
        "--spawn-strategy", choices=("sandboxed", "local"), default="sandboxed"
    )
    args = parser.parse_args()
    if args.archive:
        archive = args.archive.resolve()
    else:
        from python.runfiles import runfiles

        archive = Path(
            runfiles.Create().Rlocation(
                "rules_esp_idf/tests/distribution/rules_esp_idf.tar.gz"
            )
        )
    integrity = (
        "sha256-"
        + base64.b64encode(hashlib.sha256(archive.read_bytes()).digest()).decode()
    )
    reports = args.report_dir or Path(
        os.environ.get("TEST_UNDECLARED_OUTPUTS_DIR")
        or tempfile.mkdtemp(prefix="esp-idf-example-reports-")
    )
    reports.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="esp-idf-examples-", dir=os.environ.get("TEST_TMPDIR")
    ) as temporary:
        root = Path(temporary)
        cache = args.repository_cache or root / "downloads"
        for example in args.example or ESP_IDF_EXAMPLES:
            name = example.replace("/", "_")
            project = root / name
            project.mkdir()
            prefix = "rules_esp_idf/examples/esp-idf/" + example + "/"
            # Extract only this project's owned files, not its parent/siblings/rules.
            with tarfile.open(archive) as stream:
                for member in stream.getmembers():
                    if member.isfile() and member.name.startswith(prefix):
                        relative = Path(member.name[len(prefix) :])
                        if relative.is_absolute() or ".." in relative.parts:
                            raise ValueError("Invalid example archive path")
                        target = project / relative
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(stream.extractfile(member).read())
            module = project / "MODULE.bazel"
            declaration = module.read_text()
            declaration, count = re.subn(
                r"local_path_override\(\s*module_name\s*=\s*\"rules_esp_idf\",\s*path\s*=\s*\"[^\"]+\",?\s*\)",
                'archive_override(module_name="rules_esp_idf", urls=['
                + json.dumps(archive.as_uri())
                + "], integrity="
                + json.dumps(integrity)
                + ', strip_prefix="rules_esp_idf")',
                declaration,
            )
            if count != 1:
                raise ValueError(
                    "Example must have one explicit rules selection: " + example
                )
            module.write_text(declaration)
            signed = example in ("security/signed_artifacts", "security/tee/tee_secure_ota")
            if signed:
                from esp_idf.private.runtime.security import esp_idf_secure
                esp_idf_secure(["generate-signing-key", "--version", "2", str(project / "release.pem")])
                esp_idf_secure(["extract-public-key", "--version", "2", "--keyfile", str(project / "release.pem"), str(root / "verification.pem")])
            targets = ["//:images" if example == "storage/filesystem_images" else "//:package"]
            if example.endswith("multi_config"):
                targets += ["//:production_image"]
            if example.endswith("conditional_component"):
                targets += ["//:disabled_image"]
            command = [
                esp_idf_bazel(),
                "--nohome_rc",
                "--nosystem_rc",
                "--output_base=" + str(root / (name + "-output")),
            ]
            action_cache = args.disk_cache or root / (name + "-actions")
            report = {
                "example": example,
                "rules_archive_sha256": hashlib.sha256(
                    archive.read_bytes()
                ).hexdigest(),
                "targets": targets,
                "shared_download_cache": str(cache),
                "spawn_strategy": args.spawn_strategy,
                "disk_cache": str(action_cache),
                "reused_action_cache": args.disk_cache is not None,
            }

            def esp_idf_run(stage):
                from tests.support.execution_cache import (
                    esp_idf_local_spawns,
                    esp_idf_process_counts,
                )

                log = reports / (name + "-" + stage + ".binpb.zst")
                profile = reports / (name + "-" + stage + ".profile.gz")
                process_log = reports / (name + "-" + stage + ".log")
                with process_log.open("w") as output:
                    with subprocess.Popen(
                        command
                        + [
                            "build",
                            *targets,
                            "--jobs=8",
                            "--spawn_strategy=" + args.spawn_strategy,
                            "--disk_cache=" + str(action_cache),
                            "--repository_cache=" + str(cache),
                            "--execution_log_compact_file=" + str(log),
                            "--execution_log_sort=false",
                            "--noslim_profile",
                            "--profile=" + str(profile),
                            "--noshow_progress",
                        ],
                        cwd=project,
                        stdout=output,
                        stderr=subprocess.STDOUT,
                        text=True,
                    ) as process:
                        try:
                            status = process.wait(timeout=3600)
                        except subprocess.TimeoutExpired:
                            process.send_signal(
                                signal.SIGINT if os.name != "nt" else signal.SIGTERM
                            )
                            try:
                                process.wait(timeout=60)
                            except subprocess.TimeoutExpired:
                                process.kill()
                                process.wait(timeout=60)
                            raise RuntimeError(
                                "Example build timed out; see " + str(process_log)
                            )
                if status:
                    raise RuntimeError(example + ": " + process_log.read_text())
                counts = esp_idf_process_counts(process_log.read_text())
                report.setdefault("processes", {})[stage] = counts
                if stage == "unchanged" and any(
                    count
                    for runner, count in counts.items()
                    if runner
                    not in {
                        "internal",
                        "action cache hit",
                        "disk cache hit",
                        "remote cache hit",
                    }
                ):
                    raise AssertionError(
                        "Unchanged build executed spawns: " + repr(counts)
                    )
                if example in ESP_IDF_PUBLICATION_EXAMPLES:
                    if example == "storage/filesystem_images":
                        directory = project / "bazel-bin/_esp_idf_internal/configuration/native_publication"
                        binaries = sorted(directory.rglob("*.bin"))
                        if len(binaries) != 3:
                            raise AssertionError("Expected SPIFFS, raw FATFS and wear-levelled FATFS images")
                    else:
                        directory = project / "bazel-bin/package"
                        binaries = sorted(directory.rglob("*.bin"))
                        names = {path.name for path in binaries}
                        required = {"app.bin", "boot.bin", "data.bin"} if example.endswith("signed_artifacts") else {"app.bin", "boot.bin", "tee.bin"}
                        if not required <= names:
                            raise AssertionError("Missing published executable/data files: " + repr(names))
                        if signed:
                            for binary_name in required:
                                esp_idf_secure(["verify-signature", "--version", "2", "--keyfile", str(root / "verification.pem"), str(directory / binary_name)])
                    hashes = {str(path.relative_to(directory)): hashlib.sha256(path.read_bytes()).hexdigest() for path in binaries}
                    if not hashes or any(path.stat().st_size == 0 for path in binaries):
                        raise AssertionError("Empty example publication")
                    report.setdefault("published_sha256", {})[stage] = hashes
                    digest = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
                else:
                    binary = esp_idf_example_artifact(project, "image", ".bin")
                    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
                records = esp_idf_local_spawns(profile)
                report.setdefault("local_spawns", {})[stage] = records
                return digest, records

            report["status"] = "running"
            (reports / (name + ".json")).write_text(json.dumps(report, indent=2) + "\n")
            try:
                outputs = {}
                for stage in ("first", "unchanged"):
                    outputs[stage], _ = esp_idf_run(stage)
                if outputs["first"] != outputs["unchanged"]:
                    raise AssertionError("Unchanged example image differs")
                if example not in ESP_IDF_PUBLICATION_EXAMPLES:
                    esp_idf_example_elf(project, example)
                if example.endswith("conditional_component"):
                    disabled = esp_idf_example_artifact(
                        project, "disabled_image", ".elf"
                    ).read_bytes()
                    if b"math_add\0" in disabled or b"log_info\0" in disabled:
                        raise AssertionError("Disabled implementation linked")
                if args.cache_probe:
                    esp_idf_example_cache_probe(project, example, esp_idf_run, report)
                report.update(image_sha256=outputs, status="passed")
            except BaseException as error:
                report.update(status="failed", error=str(error))
                raise
            finally:
                (reports / (name + ".json")).write_text(
                    json.dumps(report, indent=2) + "\n"
                )
                subprocess.run(
                    command + ["shutdown"], cwd=project, capture_output=True, timeout=60
                )


if __name__ == "__main__":
    esp_idf_examples_main()
