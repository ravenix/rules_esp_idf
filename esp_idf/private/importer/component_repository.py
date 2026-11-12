"""Repository-only component discovery, Git materialization and integrity checks."""

import argparse
import json
import os
import re
from pathlib import Path

from host_tools import esp_idf_clean_environment


def esp_idf_main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "operation", choices=["validate", "git", "inventory", "catalog", "describe"]
    )
    parser.add_argument("request")
    args = parser.parse_args()
    request = json.loads(Path(args.request).read_text())
    inherited_pythonpath = os.environ.get("PYTHONPATH", "")
    environment = esp_idf_clean_environment(request["home"])
    version = re.match(r"v?(\d+)\.(\d+)(?:\.(\d+))?", request.get("version", "0.0.0"))
    sdk_version = (
        ".".join([version[1], version[2], version[3] or "0"]) if version else ""
    )
    environment.update(
        PYTHONPATH=inherited_pythonpath,
        IDF_PATH=request.get("sdk", ""),
        IDF_TARGET=request.get("chip", ""),
        IDF_VERSION=sdk_version,
        IDF_COMPONENT_CACHE_PATH=str(Path(request["home"]) / "component-cache"),
        IDF_COMPONENT_CHECK_NEW_VERSION="0",
    )
    environment.update(request.get("environment", {}))
    os.environ.clear()
    os.environ.update(environment)
    if args.operation == "catalog":
        from component_discovery import esp_idf_catalog_scan

        result = esp_idf_catalog_scan(request)
    elif args.operation == "describe":
        from idf_component_tools.manager import ManifestManager

        result = dict(manifests=[])
        for item in request["manifests"]:
            manifest = ManifestManager(Path(item["path"]).parent, item["name"]).load()
            result["manifests"].append(
                dict(version=str(manifest.version or "*"), targets=manifest.targets)
            )
    elif args.operation == "inventory":
        watched = []
        for root, all_files in request["roots"]:
            for directory, dirs, files in os.walk(root, followlinks=False):
                dirs[:] = sorted(d for d in dirs if d not in (".git", "__pycache__"))
                watched.append(directory)
                watched.extend(
                    str(Path(directory) / name)
                    for name in sorted(files)
                    if all_files
                    or name == "idf_component.yml"
                    or name.startswith(("Kconfig", "sdkconfig.rename"))
                )
        result = dict(watched=watched)
    elif args.operation == "git":
        from idf_component_tools.sources.git import GitSource
        from idf_component_tools.manifest import SolvedComponent

        source = GitSource(git=request["remote"], path=request["path"])
        source.download(
            SolvedComponent.fromdict(
                dict(
                    name=request["name"],
                    source=source,
                    version=request["commit"],
                    component_hash=request["component_hash"],
                )
            ),
            request["destination"],
        )
        result = {}
    else:
        from idf_component_tools.hash_tools.validate import validate_hash_eq_hashdir

        validate_hash_eq_hashdir(request["path"], request["component_hash"])
        result = {}
    print("ESP_IDF_MANAGED_RESULT=" + json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    esp_idf_main()
