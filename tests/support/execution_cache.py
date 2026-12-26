"""Build the isolated image fixture and measure execution-cache behavior."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
import re
from pathlib import Path
import signal
import subprocess
import os
import time

from tests.support.image_fixture import esp_idf_prepare_image
from tests.support.paths import esp_idf_bazel


def esp_idf_execution_records(path, fields=None):
    """Read a stream of JSON messages with bounded input buffering.

    A field projection avoids retaining each spawn's complete tool inventory.
    Original execution logs can be inspected separately, including gzip files.
    """
    decoder = json.JSONDecoder()
    records = []
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as stream:
        content, position = "", 0
        while True:
            while position < len(content) and content[position].isspace():
                position += 1
            try:
                value, end = decoder.raw_decode(content, position)
            except json.JSONDecodeError:
                chunk = stream.read(8 * 1024 * 1024)
                if not chunk:
                    if content[position:].strip():
                        raise
                    break
                content = content[position:] + chunk
                position = 0
                continue
            position = end
            for record in value if isinstance(value, list) else [value]:
                records.append(record if fields is None else {key: record[key] for key in fields if key in record})
    return records


def esp_idf_process_counts(stderr):
    """Keep actual spawn runners separate from cache hits and internal work."""
    match = re.search(r"^INFO: [\d,]+ process(?:es)?: (.+)$", stderr, re.MULTILINE)
    if not match:
        return {}
    return {kind.strip().rstrip("."): int(count.replace(",", "")) for count, kind in re.findall(r"(\d[\d,]*) ([^,]+)", match[1])}


def esp_idf_cached_spawn(record):
    """Recognize cache records separately from actual compiler executions."""
    return bool(record.get("remoteCacheHit") or record.get("runner") in {"disk cache hit", "remote cache hit"})


def esp_idf_local_spawns(profile):
    """Associate every local process with its enclosing Bazel action and source."""
    opener = gzip.open if str(profile).endswith(".gz") else open
    with opener(profile, "rt") as stream:
        events = json.load(stream)["traceEvents"]
    actions = [event for event in events if event.get("cat") == "action processing"
               and event.get("ph") == "X" and event.get("args", {}).get("mnemonic")]
    result = []
    for event in events:
        if event.get("cat") != "action count (local)" or event.get("ph") != "X":
            continue
        owners = [action for action in actions if action["tid"] == event["tid"]
                  and action["ts"] <= event["ts"]
                  and action["ts"] + action["dur"] >= event["ts"] + event["dur"]]
        if not owners:
            raise ValueError("Local process is missing its action profile: " + repr(event))
        owner = min(owners, key=lambda action: action["dur"])
        result.append(dict(mnemonic=owner["args"]["mnemonic"], name=owner.get("name", "")))
    return result


def esp_idf_local_spawn_mnemonics(profile):
    """Count actual local processes, excluding action and transport cache hits."""
    return dict(Counter(item["mnemonic"] for item in esp_idf_local_spawns(profile)))


def esp_idf_verify_application(binary, elf, project_name, project_version):
    """Check the SDK application descriptor and elf2image's embedded ELF digest."""
    payload = Path(binary).read_bytes()
    # ESP-IDF places esp_app_desc_t at the start of the first image segment:
    # 24-byte image header, 8-byte segment header, then the 256-byte descriptor.
    assert len(payload) >= 288 and payload[0] == 0xE9, binary
    assert int.from_bytes(payload[32:36], "little") == 0xABCD5432, binary
    version = payload[48:80].split(b"\0", 1)[0].decode("utf-8")
    name = payload[80:112].split(b"\0", 1)[0].decode("utf-8")
    assert (name, version) == (project_name[:31], project_version[:31]), (binary, name, version)
    assert payload[176:208] == hashlib.sha256(Path(elf).read_bytes()).digest(), (binary, "ELF digest")


def esp_idf_output_hashes(workspace):
    result = {}
    for publication in ("factory_package", "ota_package"):
        root = workspace / "bazel-bin/app" / publication
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.suffix in (".bin", ".elf"):
                result[publication + "/" + str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
        name = "factory_checked" if publication == "factory_package" else "ota_checked"
        esp_idf_verify_application(root / (name + ".bin"), root / (name + ".elf"), "fixture", "1")
    assert result, "Missing published image artifacts"
    return result


def esp_idf_run(work_dir, bazel=None, version=None, chip=None, build_system=None, manifest_probe=False,
                legacy_drivers=False, repository_cache=None, action_cache=None, bootloader_build_system=None, spawn_strategy="sandboxed", jobs=4, rules=None):
    root = Path(work_dir).resolve()
    workspace = root / "consumer"
    esp_idf_prepare_image(workspace, rules=rules, version=version, chip=chip, build_system=build_system, manifest_probe=manifest_probe,
                              legacy_drivers=legacy_drivers, bootloader_build_system=bootloader_build_system)
    bazel = bazel or esp_idf_bazel()
    command = [bazel, "--nohome_rc", "--nosystem_rc", "--output_base=" + str(root / "output")]
    cache_options = ["--repository_cache=" + str(repository_cache)] if repository_cache else []
    report = {"execution_cache_hits_measured": False, "spawn_strategy": spawn_strategy, "jobs": jobs, "stages": {}}
    disk_cache = Path(action_cache).resolve() if action_cache else root / "disk_cache"
    if action_cache:
        report["reused_action_cache"] = str(disk_cache)
        # A warm first build can reuse every downstream action without fetching
        # intermediate models. The probe reads these two declared artifacts.
        cache_options.append("--remote_download_regex=.*/app/_esp_idf_internal/(factory|ota|bootloader)/model[.]json")

    def esp_idf_build(stage):
        # Template re-expansion also records every reused compiler action. Keep
        # their complete inventories deduplicated, including source-edit stages.
        # The unslimmed profile identifies each actually executed source/owner.
        log = root / (stage + ".compact")
        profile = root / (stage + ".profile.gz")
        build_timeout = 3600
        arguments = command + ["build", "//app:images", "--jobs=" + str(jobs), "--spawn_strategy=" + spawn_strategy, "--noshow_progress", *cache_options,
                                    "--disk_cache=" + str(disk_cache), "--execution_log_sort=false", "--noslim_profile", "--profile=" + str(profile), "--execution_log_compact_file=" + str(log)]
        started = time.monotonic()
        with subprocess.Popen(arguments, cwd=workspace, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
            try:
                stdout, stderr = process.communicate(timeout=build_timeout)
            except subprocess.TimeoutExpired as error:
                # Give the Bazel client a chance to cancel its server command;
                # killing only the client can leave the build running and make
                # fixture shutdown wait indefinitely for the command lock.
                process.send_signal(signal.SIGINT if os.name != 'nt' else signal.SIGTERM)
                try:
                    stdout, stderr = process.communicate(timeout=60)
                except subprocess.TimeoutExpired:
                    process.kill()
                    stdout, stderr = process.communicate(timeout=60)
                (root / (stage + ".log")).write_text(stdout + stderr)
                raise RuntimeError(f"Image stage {stage} exceeded {build_timeout}s; see {root / (stage + '.log')}") from error
            result = subprocess.CompletedProcess(arguments, process.returncode, stdout, stderr)
        (root / (stage + ".log")).write_text(result.stdout + result.stderr)
        if result.returncode:
            raise RuntimeError(result.stderr[-8000:])
        processes = esp_idf_process_counts(result.stderr)
        records = esp_idf_local_spawns(profile)
        report["stages"][stage] = {
            "wall_seconds": round(time.monotonic() - started, 3),
            "processes": processes,
            "local_spawn_mnemonics": dict(Counter(item["mnemonic"] for item in records)),
            "local_spawns": records,
            "profile": profile.name,
            "cached_spawns": processes.get("disk cache hit", 0),
            "output_sha256": esp_idf_output_hashes(workspace),
            "execution_log": log.name,
        }
        # Preserve completed-stage evidence even if a later stage fails.
        (root / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        return records

    try:
        esp_idf_build("baseline")
        model_path = next((workspace / "bazel-out").glob("*/bin/app/_esp_idf_internal/factory/model.json"))
        model = json.loads(model_path.read_text())
        report["build_system"] = dict(requested=build_system or "v2", selected=model["build_system"])
        assert report["build_system"]["selected"] == (build_system or "v2")
        boot_model = json.loads(next((workspace / "bazel-out").glob("*/bin/app/_esp_idf_internal/bootloader/model.json")).read_text())
        report["build_system"].update(bootloader_requested=bootloader_build_system or build_system or "v2", bootloader_selected=boot_model["build_system"])
        assert report["build_system"]["bootloader_requested"] == report["build_system"]["bootloader_selected"]
        if manifest_probe:
            profile = model["profiles"]["build"]
            ota_model = json.loads(next((workspace / "bazel-out").glob("*/bin/app/_esp_idf_internal/ota/model.json")).read_text())
            # Managed identities retain the SDK's native namespace spelling.
            name = profile["resolved_components"]["espressif/catalog_probe"]
            node = profile["sdk_components"][name]
            assert "unselected_probe" in profile["sdk_components"], "Optional fixture was not imported"
            assert "unselected_probe" not in node["closure"], "An optional dependency became a strong requirement"
            assert "freertos" in node["public"], "Manifest public requirement lost"
            assert "log" in node["private"], "Manifest private requirement lost"
            assert ("esp_timer" in node["private"]) == (chip == "esp32c6"), "Manifest target condition lost"
            assert "esp_event" not in node["public"], "Factory acquired the OTA-only manifest requirement"
            ota_profile = ota_model["profiles"]["build"]
            ota_name = ota_profile["resolved_components"]["espressif/catalog_probe"]
            assert "esp_event" in ota_profile["sdk_components"][ota_name]["public"], "Resolved Kconfig manifest requirement lost"
            report["manifest_requirements_verified"] = True
            report["optional_sdk_exclusion_verified"] = True

        unchanged = esp_idf_build("unchanged")
        assert not [item for item in unchanged if item["mnemonic"].startswith("EspIdf")], "Unchanged build executed productive image actions"
        source = workspace / "app/main/main.cpp"
        original = source.read_text()
        # A reused diagnostic cache can already contain an earlier source probe.
        # Require new compiler executions without changing the original baseline.
        nonce = hashlib.sha256((str(root) + ":" + str(time.time_ns())).encode()).hexdigest()
        report["source_mutation_nonce"] = nonce
        source.write_text('/* cache probe ' + nonce + ' */\nextern "C" void app_main(void) { __asm__ volatile ("nop"); }\n')
        changed = esp_idf_build("source_body")
        compiles = [item for item in changed if item["mnemonic"] == "EspIdfCompile"]
        assert len(compiles) == 2, "Source edit must compile exactly one main.cpp per application configuration"
        for configuration in ("factory", "ota"):
            assert any("//app:main/main.cpp " in item["name"] and item["name"].endswith("//app:" + configuration + "_image")
                       for item in compiles), "Missing main.cpp execution for " + configuration
        assert not [item for item in changed if item.get("mnemonic") in {"EspIdfConfigure", "EspIdfSdkSourceIndex", "EspIdfCompilePlan", "EspIdfGeneratorPlan"}], "Native body edit invalidated configuration/planning"

        assert report["stages"]["source_body"]["output_sha256"] != report["stages"]["baseline"]["output_sha256"], "Source probe did not change image bytes"
        source.write_text(original)
        esp_idf_build("source_return")
        assert not report["stages"]["source_return"]["local_spawn_mnemonics"].get("EspIdfCompile"), "Source return recompiled sources instead of reusing cached objects"
        assert report["stages"]["baseline"]["output_sha256"] == report["stages"]["source_return"]["output_sha256"], "Restored source did not restore image bytes"
        source.write_text(original + "\n/* trailing cache comment " + nonce + " */\n")
        comment = esp_idf_build("source_comment")
        assert not [item for item in comment if item["mnemonic"] in {"EspIdfConfigure", "EspIdfSdkSourceIndex", "EspIdfGeneratorPlan", "EspIdfCompilePlan", "EspIdfArchive", "EspIdfImage"}], "Comment edit invalidated planning/archive/image"
        assert report["stages"]["baseline"]["output_sha256"] == report["stages"]["source_comment"]["output_sha256"]
        source.write_text(original)
        esp_idf_build("comment_return")
        kconfig = workspace / "app/components/image/Kconfig.projbuild"
        kconfig_original = kconfig.read_text()
        # A fresh unused symbol makes this a genuinely new configuration even
        # when this owned workspace and its diagnostic cache are reused.
        symbol = "ESP_IDF_CACHE_PROBE_" + nonce[:16].upper()
        report["unused_configuration_symbol"] = symbol
        kconfig.write_text(kconfig_original + "\nconfig " + symbol + "\n    bool\n    default y\n")
        unused = esp_idf_build("unused_configuration_value")
        assert any(item["mnemonic"] == "EspIdfConfigure" for item in unused), "Kconfig probe did not configure"
        assert not [item for item in unused if item["mnemonic"] in {"EspIdfSdkSourceIndex", "EspIdfArchive", "EspIdfImage"}], "Unused Kconfig value rebuilt archives or reconverted firmware"
        assert report["stages"]["baseline"]["output_sha256"] == report["stages"]["unused_configuration_value"]["output_sha256"]
        kconfig.write_text(kconfig_original)
        esp_idf_build("configuration_return")
        # Discard only this probe's outputs. Keep its private disk cache for a measured rebuild.
        result = subprocess.run(command + ["clean"], cwd=workspace, capture_output=True, text=True, timeout=180)
        if result.returncode:
            raise RuntimeError(result.stderr)
        assert not (workspace / "bazel-bin/app/factory_package/factory_checked.bin").exists(), "Clean retained published image"
        esp_idf_build("disk_replay")
        processes = report["stages"]["disk_replay"]["processes"]
        assert processes.get("disk cache hit", 0) > 0, "No private disk-cache hits were measured"
        local = report["stages"]["disk_replay"]["local_spawn_mnemonics"]
        uncached = sum(count for kind, count in processes.items() if kind not in {"disk cache hit", "action cache hit", "internal"})
        assert sum(local.values()) == uncached, "Profile does not account for every executed process"
        assert not {kind: count for kind, count in local.items() if kind not in {"CopyFile", "PyVenvRewriteBin"} and count}, "Replay executed image actions instead of reusing cached outputs"
        assert report["stages"]["baseline"]["output_sha256"] == report["stages"]["disk_replay"]["output_sha256"]
        report["execution_cache_hits_measured"] = True
        (root / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        return report
    finally:
        if "original" in locals():
            source.write_text(original)
        if "kconfig_original" in locals():
            kconfig.write_text(kconfig_original)
        subprocess.run(command + ["shutdown"], cwd=workspace, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)


def esp_idf_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--bazel", default=esp_idf_bazel())
    args = parser.parse_args()
    print(json.dumps(esp_idf_run(args.work_dir, args.bazel), indent=2, sort_keys=True))


if __name__ == "__main__":
    esp_idf_main()
