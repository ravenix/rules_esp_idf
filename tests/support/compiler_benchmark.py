"""Compare complete compiler-payload inspection against an explicit rules snapshot.

The distribution and baseline are read-only inputs selected by the caller. This
probe never acquires tools, executes a compiler or changes SDK/runtime selection.
CPU and wall times are reported separately; OS file-cache state can affect wall time.
"""

import argparse
import importlib.util
import json
import time
from pathlib import Path

from esp_idf.private.importer.compiler_contract import esp_idf_target_digest


def esp_idf_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--distribution", type=Path, required=True)
    parser.add_argument("--sysroot-triple", required=True)
    parser.add_argument("--gcc-version", required=True)
    parser.add_argument("--expected-digest")
    parser.add_argument("--samples", type=int, default=2)
    parser.add_argument("--limit-seconds", type=float, default=300)
    args = parser.parse_args()
    if args.samples < 1 or args.limit_seconds <= 0:
        parser.error("samples and limit-seconds must be positive")
    path = args.baseline / "esp_idf/private/importer/compiler_contract.py"
    spec = importlib.util.spec_from_file_location("esp_idf_baseline_contract", path)
    baseline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(baseline)
    implementations = [
        ("baseline", baseline.esp_idf_target_digest),
        ("current", esp_idf_target_digest),
    ]
    results, expected = [], args.expected_digest
    for sample in range(args.samples):
        # Alternate order to expose rather than conceal warm filesystem effects.
        for name, inspect in (
            implementations if sample % 2 == 0 else reversed(implementations)
        ):
            wall, cpu = time.perf_counter(), time.process_time()
            digest = inspect(args.distribution, args.sysroot_triple, args.gcc_version)
            result = dict(
                implementation=name,
                sample=sample,
                digest=digest,
                seconds=time.perf_counter() - wall,
                cpu_seconds=time.process_time() - cpu,
            )
            print(json.dumps(result, sort_keys=True), flush=True)
            results.append(result)
            expected = expected or digest
            if digest != expected:
                raise AssertionError(
                    "Compiler v1 digest differs from the baseline/expected contract"
                )
            if name == "current" and result["seconds"] > args.limit_seconds:
                raise AssertionError(
                    "Complete inspection exceeds the selected repository time budget"
                )
    print(json.dumps(dict(digest=expected, samples=results), sort_keys=True))


if __name__ == "__main__":
    esp_idf_main()
