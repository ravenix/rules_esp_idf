"""Validate a pinned full SDK archive and its source version through public APIs."""
import json
from pathlib import Path
import subprocess

from tests.support.paths import esp_idf_bazel, esp_idf_module_root


def esp_idf_run(root, version):
    root = Path(root)
    workspace = root / "consumer"
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "MODULE.bazel").write_text(
        'module(name="release_fixture")\n'
        'bazel_dep(name="rules_esp_idf", version="0.0.0")\n'
        'local_path_override(module_name="rules_esp_idf", path=' + json.dumps(str(esp_idf_module_root())) + ')\n'
        'sources=use_extension("@rules_esp_idf//esp_idf:extensions.bzl", "esp_idf")\n'
        'sources.sdk(name="esp_idf", version=' + json.dumps(version) + ')\n'
        'use_repo(sources,"esp_idf","esp_idf_constraints")\n')
    (workspace / "BUILD.bazel").touch()
    command = [esp_idf_bazel(), "--batch", "--output_base=" + str(root / "output"), "query",
               "set(@esp_idf//:sdk @esp_idf_constraints//file:constraints.txt)", "--lockfile_mode=off"]
    result = subprocess.run(command, cwd=workspace, capture_output=True, text=True, timeout=1800)
    (root / "release.log").write_text(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError(result.stderr[-8000:])
    # Repository creation verifies the full archive's integrity and compares its
    # numeric version.cmake with the requested release before emitting this file.
    descriptor = root / "output/external/rules_esp_idf++esp_idf+esp_idf/_metadata/sdk.json"
    release = json.loads(descriptor.read_text())
    assert release["origin"] == "catalog"
    assert release["version"] == version
    (root / "report.json").write_text(json.dumps(release, indent=2) + "\n")
    return release
