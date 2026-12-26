"""Prepare/analyze real SDK image with a foreign worker using cquery/aquery only."""

from tests.support.paths import esp_idf_bazel

import argparse
import json
import os
from pathlib import Path
import subprocess

from tests.support.multi_chip_check import ESP_IDF_MODULE, esp_idf_prepare

# Origin: tests/support/execution_check.py synthetic SDK/consumer fixture below.
# Rationale: Fixed test input/expected contract; never used to select production SDK values.
ESP_IDF_PLATFORMS = {
    "linux-amd64": ("linux", "x86_64"),
    "linux-arm64": ("linux", "aarch64"),
    "macos": ("osx", "x86_64"),
    "macos-arm64": ("osx", "aarch64"),
    "win64": ("windows", "x86_64"),
    "win-arm64": ("windows", "aarch64"),
}


def esp_idf_prepare_execution(root, chips, version, host, rules=None):
    system, cpu = ESP_IDF_PLATFORMS[host]
    esp_idf_prepare(root, chips, version, rules=rules)
    path = root / "MODULE.bazel"
    path.write_text(path.read_text().replace('idf.sdk(name="esp_idf", ', 'idf.sdk(name="esp_idf", execution_hosts=["local",' + json.dumps(host) + '], ') + '\nbazel_dep(name="platforms", version="1.1.0")\nregister_execution_platforms("//:worker")\n')
    path = root / "BUILD.bazel"
    path.write_text(path.read_text() + f'platform(name="worker", constraint_values=["@platforms//os:{system}","@platforms//cpu:{cpu}"], exec_properties={{"fixture_worker":{json.dumps(host)}}})\n')


def esp_idf_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--output-base", type=Path, required=True)
    parser.add_argument("--rules-root", type=Path)
    parser.add_argument("--execution-host", choices=ESP_IDF_PLATFORMS, required=True)
    parser.add_argument("--version", default="6.1-beta1")
    parser.add_argument("--chips", nargs="+", default=["esp32c5"])
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--aquery-output", type=Path)
    args = parser.parse_args()
    root = args.work_dir.resolve()
    if root == ESP_IDF_MODULE or ESP_IDF_MODULE in root.parents or root in ESP_IDF_MODULE.parents:
        parser.error("Keep generated consumers outside the checkout")
    esp_idf_prepare_execution(root, args.chips, args.version, args.execution_host, rules=args.rules_root)
    if not args.prepare_only:
        expression = "set(" + " ".join("//:" + chip + "_image" for chip in args.chips) + ")"
        command = [esp_idf_bazel(), "--output_base=" + str(args.output_base.resolve()),
                   "aquery" if args.aquery_output else "cquery",
                   "deps(" + expression + ")" if args.aquery_output else expression,
                   "--lockfile_mode=off"]
        if args.aquery_output:
            command += ["--output=jsonproto"]
            with args.aquery_output.open("w") as output:
                subprocess.run(command, cwd=root, env=dict(os.environ), stdout=output, check=True)
        else:
            subprocess.run(command, cwd=root, env=dict(os.environ), check=True)


if __name__ == "__main__":
    esp_idf_main()
