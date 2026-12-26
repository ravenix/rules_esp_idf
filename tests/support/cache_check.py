"""Compare independently declared SDK action graphs in an isolated consumer."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tests.support.paths import esp_idf_module_root, esp_idf_bazel
from tests.support.cache_graph import EspIdfGraph
from tests.support.multi_chip_check import esp_idf_prepare as esp_idf_prepare_chips

# Origin: tests/support/paths.py module-root/runfiles resolution.
# Rationale: Locate this module in standalone and archived test consumers.
ESP_IDF_MODULE = esp_idf_module_root()


def esp_idf_check_unselected_archive(
    query, external, toolset, baseline, stamps, read_binding=None
):
    """Mutate the actual SDK manifest, preserving every selected archive."""
    repository, relative = toolset["manifest"].split("//", 1)
    package, filename = relative.split(":", 1)
    manifest = external / repository.lstrip("@") / package / filename
    original = manifest.read_bytes()
    content = json.loads(original)
    compiler = toolset["compiler"]
    selected = toolset["tools"][compiler]
    tool = next(tool for tool in content["tools"] if tool["name"] == compiler)
    version = next(
        version
        for version in tool["versions"]
        if version["name"] == selected["version"]
    )
    candidates = sorted(
        host
        for host, record in version.items()
        if isinstance(record, dict)
        and "sha256" in record
        and host != selected["download_host"]
    )
    if not candidates:
        return dict(skipped="Compiler version has no unselected host archive")
    host = candidates[0]
    version[host]["sha256"] = (
        "f" * 64 if version[host]["sha256"] != "f" * 64 else "e" * 64
    )
    mnemonics = (
        "CppCompile",
        "EspIdfArchive",
        "EspIdfConfig",
        "EspIdfLink",
        "EspIdfLinker",
        "EspIdfImage",
    )
    records = baseline.records(mnemonics=mnemonics)
    before_stamps = stamps()
    # Keep recovery bytes outside the watched SDK tree if the query process or
    # editor is terminated before the finally block can restore the manifest.
    backup = external.parent / (
        "esp-idf-manifest-" + hashlib.sha256(original).hexdigest() + ".backup"
    )
    backup.write_bytes(original)
    try:
        manifest.write_text(json.dumps(content, indent=2) + "\n")
        after = query("unselected_host_archive")
        assert after.records(mnemonics=mnemonics) == records, (
            "Unselected host archive changed selected action definitions"
        )
        assert stamps() == before_stamps, (
            "Unselected host archive re-extracted selected distributions"
        )
        if read_binding:
            binding = read_binding()
            inventory = binding.get(
                "compiler_inventory",
                (binding.get("compiler_family") or {}).get("downloads", {}),
            )
            assert inventory[host] == version[host]["sha256"], (
                "Probe did not reach the selected toolset's reviewed inventory"
            )
    finally:
        manifest.write_bytes(original)
    after = query("unselected_host_archive_return")
    assert after.records(mnemonics=mnemonics) == records
    assert stamps() == before_stamps
    return dict(
        host=host,
        action_definitions_stable=True,
        distribution_stamps_stable=True,
        return_stable=True,
    )


def esp_idf_prepare(root, rules, chip, version):
    esp_idf_prepare_chips(root, [chip], version)
    module = (root / "MODULE.bazel").read_text().replace('name="esp_idf"', 'name="first_sdk"').replace('use_repo(idf, "esp_idf", "esp_idf_sources")', 'use_repo(idf, "first_sdk", "first_sdk_sources")').replace('@esp_idf//', '@first_sdk//')
    module = module.replace(str(ESP_IDF_MODULE), str(rules))
    block = f'idf.sdk(name="second_sdk",version={json.dumps(version)})\nuse_repo(idf,"second_sdk","second_sdk_sources")\n'
    module += "\n" + block
    build = (root / "BUILD.bazel").read_text().replace("@esp_idf//", "@first_sdk//").replace("@esp_idf_sources//", "@first_sdk_sources//").replace(chip + "_", "first_")
    build = build.replace('name="application"', 'name="first_application"').replace(':application', ':first_application')
    for stem in ["app_config", "boot_config"]:
        build = build.replace('name="' + stem + '"', 'name="first_' + stem + '"').replace(':' + stem, ':first_' + stem)
    extra = "\n".join(line.replace("first_", "second_").replace("@first_sdk//", "@second_sdk//") for line in build.splitlines() if line.startswith(("esp_idf_project(", "esp_idf_import_project(", "esp_idf_config(", "esp_idf_image(", "esp_idf_partition(", "esp_idf_package(")))
    build += "\n" + extra + "\n"
    (root / "MODULE.bazel").write_text(module)
    (root / "BUILD.bazel").write_text(build)
    return module, build, block


def esp_idf_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--output-base", type=Path, required=True)
    parser.add_argument("--rules-root", type=Path)
    parser.add_argument("--bazel", default=esp_idf_bazel())
    args = parser.parse_args()
    esp_idf_prepare(args.work_dir, args.rules_root or ESP_IDF_MODULE, "esp32c5", "6.1-beta1")
    result = subprocess.run(
        [
            args.bazel,
            "--batch",
            "--output_base=" + str(args.output_base),
            "aquery",
            "deps(set(//:first_image //:second_image))",
            "--output=jsonproto",
            "--noshow_progress",
        ],
        cwd=args.work_dir,
        capture_output=True,
        text=True,
        timeout=600,
    )
    if result.returncode:
        raise RuntimeError(result.stderr[-8000:])
    graph = args.work_dir / "graph.json"
    graph.write_text(result.stdout)
    parsed = EspIdfGraph(graph)
    assert (
        sum(action["mnemonic"] == "EspIdfCompilePlan" for action in parsed.actions) == 4
    )
    print(
        json.dumps(
            dict(execution_cache_hits_measured=False, action_count=len(parsed.actions))
        )
    )


if __name__ == "__main__":
    esp_idf_main()
