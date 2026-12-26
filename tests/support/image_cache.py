"""Inspect the forward-only action graph in an isolated image consumer."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
from tests.support.cache_graph import EspIdfGraph
from tests.support.image_fixture import esp_idf_prepare_image
from tests.support.paths import esp_idf_bazel


def esp_idf_native_keys(graph):
    return {tuple(graph.paths[item] for item in action.get("outputIds", [])): action["actionKey"]
            for action in graph.actions if action["mnemonic"] in ("CppCompile", "EspIdfCompilePlan")}


def esp_idf_difference(before, after):
    a, b = esp_idf_native_keys(before), esp_idf_native_keys(after)
    return dict(removed=len(a.keys()-b.keys()), added=len(b.keys()-a.keys()), changed=sum(a[key]!=b[key] for key in a.keys()&b.keys()))


def esp_idf_sdk_source_body_probe(base, query, before):
    source = base / "external/rules_esp_idf++esp_idf+esp_idf_build_sources/components/esp_wifi/src/wifi_init.c"
    if base.resolve() not in source.resolve().parents:
        raise ValueError("SDK body probe requires a private extraction under its output base")
    model = next(base.glob("execroot/*/bazel-out/*/bin/app/_esp_idf_internal/factory/model.json"))
    original, model_before = source.read_bytes(), model.read_bytes()
    mode = source.stat().st_mode & 0o777
    def replace(content):
        temporary = source.with_name("wifi_init.cache-probe.tmp")
        temporary.write_bytes(content)
        temporary.chmod(mode)
        os.replace(temporary, source)  # Break potential hardlinks before writing.
    try:
        replace(original + b"\n/* Isolated SDK source-body cache probe. */\n")
        after = query("sdk_source_body")
        result = esp_idf_difference(before, after)
        assert result == dict(removed=0, added=0, changed=0), result
        assert model.read_bytes() == model_before, "SDK body edit changed CMake metadata (check IDF_VER/git dirty state)"
        return result
    finally:
        replace(original)


def esp_idf_main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report-dir",type=Path,required=True)
    parser.add_argument("--bazel",default=esp_idf_bazel())
    parser.add_argument("--bindings-only",action="store_true")
    parser.add_argument("--rules-root", type=Path)
    parser.add_argument("--version")
    parser.add_argument("--chip")
    parser.add_argument("--build-system")
    parser.add_argument("--bootloader-build-system", choices=("v1", "v2"))
    parser.add_argument("--legacy-drivers",action="store_true")
    parser.add_argument("--manifest-probe",action="store_true")
    args=parser.parse_args()
    args.report_dir.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="esp-idf-graph-", dir=os.environ.get("TEST_TMPDIR")) as temporary:
        base=Path(temporary)
        workspace=base/"consumer"
        esp_idf_prepare_image(workspace,rules=args.rules_root,version=args.version,chip=args.chip,build_system=args.build_system,legacy_drivers=args.legacy_drivers,manifest_probe=args.manifest_probe,bootloader_build_system=args.bootloader_build_system)
        command=[args.bazel,"--batch","--output_base="+str(base/"output"),"aquery","deps(//app:images)","--output=jsonproto","--noshow_progress"]
        result=subprocess.run(command,cwd=workspace,capture_output=True,text=True,timeout=600)
        (args.report_dir/"analysis.log").write_text(result.stderr)
        if result.returncode:
            raise RuntimeError(result.stderr[-8000:])
        graph=base/"graph.json"
        graph.write_text(result.stdout)
        parsed=EspIdfGraph(graph)
        # aquery serializes ordinary analysis actions, not map_directory's
        # templates or execution-expanded compiler/archive spawns. The latter
        # are measured separately by the build execution probe.
        counts={name:sum(action["mnemonic"]==name for action in parsed.actions) for name in ("EspIdfConfigure","EspIdfGeneratorPlan","EspIdfCompilePlan","EspIdfLink","EspIdfImage","EspIdfPartition","EspIdfPackage")}
        assert all(counts.values()), counts
        report=dict(action_counts=counts,expanded_actions_measured=False,execution_cache_hits_measured=False)
        (args.report_dir/"report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
        print(json.dumps(report,sort_keys=True))


if __name__=="__main__":
    esp_idf_main()
