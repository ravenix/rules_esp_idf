"""Analyze minimal native image for multiple SDK targets using cquery only.

Generated workspaces, SDK models and reports remain outside the checkout.
This checks model/analysis compatibility, not compiler execution or hardware.
"""

from tests.support.paths import esp_idf_module_root
from tests.support.paths import esp_idf_bazel

import argparse
import json
import os
from pathlib import Path
import subprocess

# Origin: tests/support/paths.py module-root/runfiles resolution.
# Rationale: Locate this module in standalone and archived test consumers.
ESP_IDF_MODULE = esp_idf_module_root()


def esp_idf_prepare(root, chips, version, rules=None):
    root.mkdir(parents=True, exist_ok=True)
    module = root / "MODULE.bazel"
    if module.exists() and not module.read_text().startswith('module(name="multi_chip_consumer")'):
        raise ValueError("Refusing to overwrite another workspace")
    lines = ['module(name="multi_chip_consumer")',
             'bazel_dep(name="rules_esp_idf", version="0.0.0")',
             'bazel_dep(name="rules_cc", version="0.2.18")',
             f'local_path_override(module_name="rules_esp_idf", path={json.dumps(str(rules or ESP_IDF_MODULE))})',
             'idf = use_extension("@rules_esp_idf//esp_idf:extensions.bzl", "esp_idf")',
             f'idf.sdk(name="esp_idf", version={json.dumps(version)})',
             'use_repo(idf, "esp_idf", "esp_idf_sources")']
    build = ['load("@rules_cc//cc:defs.bzl", "cc_library")', 'load("@rules_esp_idf//esp_idf:defs.bzl", "esp_idf_component", "esp_idf_image", "esp_idf_partition", "esp_idf_package", "esp_idf_config", "esp_idf_project")',
             'package(default_visibility=["//visibility:public"])',
             'exports_files(["sdkconfig.defaults", "partitions.csv"])',
             'cc_library(name="neutral", srcs=["neutral.c"])',
             'esp_idf_component(name="main", srcs=["main.c"], deps=[":neutral"])']
    build += [
        'esp_idf_project(project_version="1", name="application", project_name="probe", cmake_inputs=["partitions.csv"], deps=[":main"])',
        'esp_idf_config(name="app_config", project=":application", sdk="@esp_idf//:sdk", build_system="v2", defaults=["sdkconfig.defaults"])',
        'esp_idf_config(name="boot_config", project="@esp_idf//:bootloader", sdk="@esp_idf//:sdk", build_system="v2", defaults=["sdkconfig.defaults"])',
    ]
    for chip in chips:
        if not chip.isascii() or not chip.isalnum() or chip != chip.lower():
            raise ValueError("Invalid native target: " + chip)
        for kind in ("app", "boot"):
            name = chip + "_" + kind
            partition = "factory" if kind == "app" else "bootloader"
            build += [f'esp_idf_image(name="{name}",config=":{kind}_config",chip="{chip}")',
                      f'esp_idf_partition(name="{name}_checked", image=":{name}", partition="{partition}", layout=":{chip}_app")']
        build += [f'',
                  f'esp_idf_package(name="{chip}_image",partitions=[":{chip}_app_checked",":{chip}_boot_checked"])']
    module.write_text("\n".join(lines) + "\n")
    (root / "BUILD.bazel").write_text("\n".join(build) + "\n")
    (root / "main.c").write_text("extern int neutral(void); void app_main(void) { (void)neutral(); }\n")
    (root / "neutral.c").write_text("int neutral(void) { return 1; }\n")
    (root / "sdkconfig.defaults").write_text("CONFIG_ESPTOOLPY_FLASHSIZE_4MB=y\nCONFIG_PARTITION_TABLE_CUSTOM=y\nCONFIG_PARTITION_TABLE_CUSTOM_FILENAME=\"partitions.csv\"\n")
    (root / "partitions.csv").write_text("nvs,data,nvs,0x9000,0x6000\nphy_init,data,phy,0xf000,0x1000\nfactory,app,factory,0x10000,0x200000\n")


def esp_idf_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--output-base", type=Path, required=True)
    parser.add_argument("--rules-root", type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--chips", nargs="+", required=True)
    parser.add_argument("--repository-cache", help="Explicit content-addressed download cache; output state stays isolated.")
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    root = args.work_dir.resolve()
    if root == ESP_IDF_MODULE or ESP_IDF_MODULE in root.parents or ESP_IDF_MODULE == root.parent:
        parser.error("Keep generated consumers outside the rules module")
    esp_idf_prepare(root, args.chips, args.version, rules=args.rules_root)
    if not args.prepare_only:
        cache_options = ["--repository_cache=" + args.repository_cache] if args.repository_cache else []
        targets = " ".join("//:" + chip + suffix for chip in args.chips for suffix in ("_image",))
        subprocess.run([esp_idf_bazel(), "--output_base=" + str(args.output_base.resolve()), "cquery", "set(" + targets + ")", *cache_options],
                       cwd=root, env=dict(os.environ), check=True)
        for chip in args.chips:
            subprocess.run([esp_idf_bazel(), "--output_base=" + str(args.output_base.resolve()),
                "cquery", "@esp_idf//tools:flash",
                "--@rules_esp_idf//tools:package=//:" + chip + "_image",
                "--@rules_esp_idf//tools:port=fixture-port", *cache_options],
                cwd=root, env=dict(os.environ), check=True)


if __name__ == "__main__":
    esp_idf_main()
