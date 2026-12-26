"""Inspect independent SDK source/runtime ownership in the forward action graph."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tests.support.paths import esp_idf_module_root, esp_idf_bazel
from tests.support.cache_graph import EspIdfGraph

# Origin: tests/support/paths.py module-root/runfiles resolution.
# Rationale: Locate this module in standalone and archived test consumers.
ESP_IDF_MODULE = esp_idf_module_root()
def esp_idf_prepare(root, rules=None):

    root.mkdir(parents=True, exist_ok=True)
    existing = root / "MODULE.bazel"
    if existing.exists() and not existing.read_text().lstrip().startswith('module(name = "multi_sdk_consumer")'):
        raise ValueError("Refusing to overwrite a different consumer workspace")
    module = ['module(name = "multi_sdk_consumer")',
              'bazel_dep(name="rules_esp_idf",version="0.0.0")',
              f'local_path_override(module_name="rules_esp_idf",path={json.dumps(str(rules or ESP_IDF_MODULE))})',
              'idf=use_extension("@rules_esp_idf//esp_idf:extensions.bzl","esp_idf")']
    build = ['load("@rules_esp_idf//esp_idf:defs.bzl", "esp_idf_component","esp_idf_image","esp_idf_partition","esp_idf_package","esp_idf_config", "esp_idf_project")',
             'package(default_visibility=["//visibility:public"])',
             'exports_files(["sdkconfig.defaults","partitions.csv"])',
             'esp_idf_component(name="main",srcs=["main.c"])']
    for suffix, version in [("60", "6.0.2"), ("61", "6.1-beta1")]:
        sdk, prefix = "sdk" + suffix + "_build", "idf" + suffix
        module += [f'idf.sdk(name="{sdk}",version="{version}")', f'use_repo(idf,"{sdk}", "{sdk}_sources")']
        lifecycle = "v1" if suffix == "60" else "v2"
        build += [
            f'esp_idf_project(project_version="1", name="project{suffix}", project_name="probe", cmake_inputs=["partitions.csv"], deps=[":main"])',
            f'esp_idf_config(name="factory{suffix}", project=":project{suffix}", sdk="@{sdk}//:sdk", build_system="v2", defaults=["sdkconfig.defaults"])',
            f'esp_idf_config(name="bootloader{suffix}", project="@{sdk}//:bootloader", sdk="@{sdk}//:sdk", build_system="{lifecycle}", defaults=["sdkconfig.defaults"])',
            f'esp_idf_image(name="app{suffix}",config=":factory{suffix}",chip="esp32c5")',
            f'esp_idf_image(name="boot{suffix}",config=":bootloader{suffix}",chip="esp32c5")',
            f'esp_idf_partition(name="app{suffix}_checked", image=":app{suffix}", partition="factory")',
            f'esp_idf_partition(name="boot{suffix}_checked", image=":boot{suffix}", partition="bootloader", layout=":app{suffix}")',
            f'esp_idf_package(name="image{suffix}",partitions=[":app{suffix}_checked",":boot{suffix}_checked"])',
        ]
    existing.write_text("\n".join(module) + "\n")
    (root / "BUILD.bazel").write_text("\n".join(build) + "\n")
    (root / "main.c").write_text("void app_main(void) {}\n")
    (root / "sdkconfig.defaults").write_text("CONFIG_ESPTOOLPY_FLASHSIZE_8MB=y\nCONFIG_PARTITION_TABLE_CUSTOM=y\nCONFIG_PARTITION_TABLE_CUSTOM_FILENAME=\"partitions.csv\"\n")
    (root / "partitions.csv").write_text("nvs,data,nvs,0x9000,0x6000\nphy_init,data,phy,0xf000,0x1000\nfactory,app,factory,0x10000,0x200000\n")


def esp_idf_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--output-base", type=Path, required=True)
    parser.add_argument("--rules-root", type=Path)
    parser.add_argument("--check-isolation", action="store_true")
    parser.add_argument("--check-mismatches", action="store_true")
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    esp_idf_prepare(args.work_dir, rules=args.rules_root)
    if args.prepare_only:
        return
    command = [
        esp_idf_bazel(),
        "--batch",
        "--output_base=" + str(args.output_base),
        "aquery",
        "deps(set(//:image60 //:image61))",
        "--output=jsonproto",
        "--noshow_progress",
    ]
    result = subprocess.run(
        command, cwd=args.work_dir, capture_output=True, text=True, timeout=600
    )
    if result.returncode:
        raise RuntimeError(result.stderr[-8000:])
    path = args.work_dir / "graph.json"
    path.write_text(result.stdout)
    graph = EspIdfGraph(path)
    external = args.output_base / "external"
    locks, package_roots = {}, {}
    for sdk in ("60", "61"):
        sdk_path = next(external.glob("*+esp_idf+sdk" + sdk + "_build/_metadata/sdk.json"))
        runtime_label = json.loads(sdk_path.read_text())["runtime"]
        runtime_repo = runtime_label.removeprefix("@@").split("//", 1)[0]
        runtime = json.loads((external / runtime_repo / "runtime.json").read_text())
        serving_repo = runtime["action_tools"].removeprefix("@@").split("//", 1)[0]
        locks[sdk] = "external/" + serving_repo + "/requirements_lock.txt"
        roots = json.loads((external / runtime_repo / "paths.json").read_text())
        package_roots[sdk] = ["external/" + root.removeprefix("@@").split("//", 1)[0] + "/" for root in roots]
    for sdk, other in [("60", "61"), ("61", "60")]:
        actions = [
            action
            for action in graph.actions
            if action["mnemonic"] == "EspIdfCompilePlan"
            and sdk in graph.targets[action["targetId"]]
        ]
        assert len(actions) == 2
        for action in actions:
            inputs = graph.inputs(action)
            assert locks[sdk] in inputs, (sdk, locks[sdk])
            assert locks[other] not in inputs, (sdk, locks[other])
            assert not any(value.startswith(tuple(package_roots[other])) for value in inputs), "Another SDK's Python package entered the action"
    if args.check_mismatches:
        build = args.work_dir / "BUILD.bazel"
        original = build.read_text()
        try:
            changed = original.replace('layout=":app61"', 'layout=":app60"', 1)
            assert changed != original, "Missing explicit cross-config layout binding"
            build.write_text(changed)
            # A checked image cannot use a layout from another SDK.
            failure = subprocess.run(
                [
                    esp_idf_bazel(),
                    "--batch",
                    "--output_base=" + str(args.output_base),
                    "cquery",
                    "//:boot61_checked",
                    "--noshow_progress",
                ],
                cwd=args.work_dir,
                capture_output=True,
                text=True,
                timeout=300,
            )
            assert failure.returncode and "same SDK and chip" in failure.stderr
        finally:
            build.write_text(original)
    print(
        json.dumps(
            dict(execution_cache_hits_measured=False, action_count=len(graph.actions))
        )
    )


if __name__ == "__main__":
    esp_idf_main()
