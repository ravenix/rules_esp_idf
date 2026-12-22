"""Measure checked compiler-launch overhead against an explicit rules snapshot.

Both snapshots use one selected SDK interpreter/lock and its declared package
manifests. The compiler process is replaced by a no-op: this measures Python
policy/dispatch work, not compilation, sandbox creation or whole-build throughput.
The SDK execroot is read-only; recipes/response files/output parents are test-local.
"""

import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import tempfile

from tests.support.execution_cache import esp_idf_execution_records
from tests.support.paths import esp_idf_module_root


# Origin: tests/support/launch_benchmark.py synthetic SDK/consumer fixture below.
# Rationale: Fixed test input/expected contract; never used to select production SDK values.
ESP_IDF_BENCHMARK_PROCESS = '''import sys,time,json
from pathlib import Path
start=time.perf_counter()
from esp_idf.private.runtime import runtime
content=Path(sys.argv[1]).read_text()
if sys.argv[4]=="baseline":
    from esp_idf.private.runtime.tools import esp_idf_main
    runtime.esp_idf_check_requirements(content,sys.argv[5])
    runtime.esp_idf_check_wheel_platforms(content)
else:
    from esp_idf.private.runtime.entry import esp_idf_main
    runtime.esp_idf_check_snapshot(content,sys.argv[5])
guarded=time.perf_counter()
import subprocess
subprocess.run=lambda *args,**kwargs:None
sys.argv=["main","esp_idf_build_unit",sys.argv[2],sys.argv[3]]
esp_idf_main()
print(json.dumps(dict(guard=guarded-start,launch=time.perf_counter()-guarded,total=time.perf_counter()-start)))
'''


def esp_idf_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True, help="Immutable baseline rules module.")
    parser.add_argument("--sdk-execroot", type=Path, required=True, help="Read-only execroot with matching SDK Python inputs.")
    parser.add_argument("--execution-log", type=Path, required=True, help="JSON/gzip spawn log from that SDK binding.")
    parser.add_argument("--recipe", type=Path, required=True, help="A canonical compile recipe from that SDK.")
    parser.add_argument("--python-version", required=True)
    parser.add_argument("--samples", type=int, default=12)
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("--samples must be positive")
    records = esp_idf_execution_records(args.execution_log, fields={"mnemonic", "commandArgs", "environmentVariables", "inputs"})
    invocation = next(record for record in records if record.get("mnemonic") == "EspIdfCompile")
    environment = {item["name"]: item["value"] for item in invocation["environmentVariables"]}
    # Standard action binaries own import initialization. The diagnostic's fresh
    # interpreter processes use the same runtime's explicit package manifests;
    # they do not assume a hand-built action PYTHONPATH or launcher internals.
    arguments = invocation["commandArgs"]
    if len(arguments) < 6 or arguments[2] != args.python_version:
        raise ValueError("Expected a lock/version-prefixed standard SDK action binary")
    lock = args.sdk_execroot / arguments[1]
    runtime = json.loads((lock.parent / "runtime.json").read_text())
    if runtime["python_version"] != args.python_version:
        raise ValueError("Recorded action and SDK runtime Python versions differ")

    def esp_idf_label_path(label):
        repository, relative = label.split("//", 1)
        package, name = relative.split(":", 1)
        root = args.sdk_execroot / "external" / repository.lstrip("@") if repository.lstrip("@") else args.sdk_execroot
        return root / package / name

    # The repository's bootstrap interpreter label can be a target alias rather
    # than a file. Measure the concrete interpreter declared by the worker's
    # standard Python toolchain, including its runfiles symlinks.
    interpreter_paths = [args.sdk_execroot / item["path"] for item in invocation["inputs"]
                         if Path(item["path"]).name in ("python3", "python" + args.python_version, "python.exe")]
    interpreters = {path.resolve() for path in interpreter_paths if path.is_file()}
    if len(interpreters) != 1:
        raise ValueError("Expected one concrete interpreter in the recorded worker inputs")
    python = interpreters.pop()
    version = subprocess.check_output([str(python), "-c", "import sys; print('%d.%d' % sys.version_info[:2])"], text=True).strip()
    if version != args.python_version:
        raise ValueError("Recorded worker interpreter and SDK runtime Python versions differ")
    paths = [str(esp_idf_label_path(label)) for label in json.loads((lock.parent / "paths.json").read_text())]
    source = esp_idf_module_root()
    from esp_idf.private.runtime.compilation import esp_idf_write_json, esp_idf_write_response
    from esp_idf.private.runtime.launch import esp_idf_unit_arguments
    results = {name: [] for name in ("baseline", "current")}
    with tempfile.TemporaryDirectory(prefix="esp-idf-launch-benchmark-", dir=os.environ.get("TEST_TMPDIR")) as temporary:
        root = Path(temporary)
        spec = json.loads(args.recipe.read_text())
        output = str(root / "objects/unit.o")
        relative = "unit/unit" + Path(spec["source"]).suffix + ".json"
        recipe = root / "compile" / relative
        esp_idf_write_json(recipe, spec)
        before, after = esp_idf_unit_arguments(dict(spec, output=output))
        for name, arguments in (("before", before), ("after", after)):
            esp_idf_write_response(root / "arguments/compile/unit" / (name + ".rsp"), arguments)
        compiler = spec["compiler"]
        suffix = ".exe" if compiler.endswith(".exe") else ""
        stem = compiler[:-len(suffix)] if suffix else compiler
        bindings = {role: stem[:-3] + driver + suffix for role, driver in (("cc", "gcc"), ("cxx", "g++"))}
        bindings.update(compile=str(root / "compile"), arguments=str(root / "arguments"), environment=spec["tool_environment"])
        for _ in range(args.samples):
            for name, module in (("baseline", args.baseline), ("current", source)):
                selected = dict(os.environ, **environment)
                selected["PYTHONPATH"] = os.pathsep.join([str(module), *paths])
                selected.pop("RULES_ESP_IDF_LAUNCH", None)
                if name == "current":
                    selected["RULES_ESP_IDF_LAUNCH"] = json.dumps(bindings)
                result = subprocess.run([str(python), "-c", ESP_IDF_BENCHMARK_PROCESS, str(lock), str(recipe), output, name, args.python_version],
                                        cwd=args.sdk_execroot, env=selected, text=True, capture_output=True, check=True)
                results[name].append(json.loads(result.stdout))
    medians = {name: {key: statistics.median(sample[key] for sample in samples) for key in samples[0]} for name, samples in results.items()}
    report = dict(medians_seconds=medians, samples=results, compiler_executed=False)
    destination = os.environ.get("TEST_UNDECLARED_OUTPUTS_DIR")
    if destination:
        (Path(destination) / "launch-benchmark.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    esp_idf_main()
