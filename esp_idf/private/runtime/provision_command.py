"""Explicit operator-only Secure Boot V1 bootstrap/update with runtime inputs."""

import argparse
import json
import os
from pathlib import Path


class EspIdfProvisionPackageFiles:
    """Resolve an explicitly selected local package; preserve the runfiles protocol."""

    def Rlocation(self, path):
        return path if Path(path).is_absolute() else None


def esp_idf_run_provision_command(arguments, resolver=None):
    parser = argparse.ArgumentParser(description="Use a checked Secure Boot V1 one-time package; bootstrap first boot changes device security state irreversibly")
    parser.add_argument("--package-dir", required=True)
    parser.add_argument("--port", required=True)
    parser.add_argument("--confirm-one-time-provisioning", action="store_true")
    options = parser.parse_args(arguments)
    # Bazel run starts in its execution root; operator-relative paths belong to
    # the caller's workspace, not a guessed source or build-output location.
    root = Path(os.environ.get("BUILD_WORKSPACE_DIRECTORY", os.getcwd()))
    directory = Path(options.package_dir)
    manifest = ((root / directory) if not directory.is_absolute() else directory) / "flasher_args.json"
    data = json.loads(manifest.read_text())
    from esp_idf.private.runtime.provision_policy import esp_idf_provisioning_policy
    policy = esp_idf_provisioning_policy(data)
    bootstrap = policy["workflow"] == "bootstrap"
    if bootstrap and not options.confirm_one_time_provisioning:
        parser.error("Bootstrap requires --confirm-one-time-provisioning before runtime/device access")
    if not options.port.strip():
        parser.error("An explicit nonempty --port is required")
    if resolver is None:
        from python.runfiles import runfiles
        resolver = runfiles.Create()
    path = resolver.Rlocation(os.environ.get("RULES_ESP_IDF_PROVISION_BINDING", "")) if resolver else None
    if not path or not Path(path).is_file():
        raise ValueError("Missing SDK provisioning runtime binding")
    binding = json.loads(Path(path).read_text())
    if (binding.get("schema") != 1 or any(not isinstance(binding.get(key), str) or not binding[key]
            for key in ("sdk_identity", "release", "python_metadata", "lock_runfile", "python_version"))
            or any(policy.get(key) != binding[key] for key in ("sdk_identity", "release", "python_metadata"))):
        raise ValueError("Provisioning package and SDK/runtime binding differ")
    from esp_idf.private.runtime.runtime import esp_idf_check_runtime
    esp_idf_check_runtime(binding["lock_runfile"], binding["python_version"])
    from esp_idf.private.runtime.flash_command import esp_idf_flash_command
    esp_idf_flash_command(str(manifest), options.port, EspIdfProvisionPackageFiles(), provision=bootstrap)
