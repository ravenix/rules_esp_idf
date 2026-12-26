"""Public package intent and operator-only SDK eFuse preflight; no device writes."""

import contextlib
import io
from pathlib import Path, PurePosixPath

from esp_idf.private.common.serialization import esp_idf_file_digest


def esp_idf_provisioning_policy(data):
    # Origin: publication.py's module-owned security_provisioning wire schema.
    # Rationale: reject incompatible package intent before any device access.
    policy = data.get("security_provisioning")
    if (not isinstance(policy, dict) or policy.get("schema") != 1 or policy.get("secure_boot") != "v1"
            or policy.get("workflow") not in ("bootstrap", "update")
            or data.get("extra_esptool_args", {}).get("chip") != "esp32"
            or any(not isinstance(policy.get(key), str) or not policy[key] for key in ("sdk_identity", "release", "python_metadata"))
            or not isinstance(policy.get("sha256"), dict) or set(policy["sha256"]) != set(data["flash_files"])):
        raise ValueError("Invalid one-time Secure Boot V1 package policy")
    return policy


def esp_idf_check_v1_device_state(efuses, bootstrap, encrypted=False):
    """Read SDK fields; never burn eFuses, expose key bytes or retain identities."""
    # Origin: ESP32 SDK eFuse field names and coding-scheme register definitions.
    # Rationale: a read-protected zero must not be mistaken for an unused key.
    if efuses["ABS_DONE_1"].get_raw() or bool(efuses["ABS_DONE_0"].get_raw()) != (not bootstrap):
        raise ValueError("Device secure-boot state does not match the V1 package purpose")
    if not bootstrap:
        return
    if efuses["FLASH_CRYPT_CNT"].get_raw() or not efuses["ABS_DONE_0"].is_writeable():
        raise ValueError("One-time provisioning requires unused, writable security state")
    if efuses.coding_scheme not in (efuses.REGS.CODING_SCHEME_NONE, efuses.REGS.CODING_SCHEME_34):
        raise ValueError("Device eFuse coding is unsupported by the SDK V1 bootstrap")
    for name in ["BLOCK2"] + (["BLOCK1"] if encrypted else []):
        field = efuses[name]
        if not field.is_readable() or not field.is_writeable():
            raise ValueError("One-time provisioning requires an unused, readable and writable key block")
        raw = field.get_raw()
        if (any(raw) if isinstance(raw, bytes) else bool(raw)):
            raise ValueError("One-time provisioning requires unused device key blocks")


@contextlib.contextmanager
def esp_idf_preflight_v1_device(port, bootstrap, encrypted=False):
    from espefuse import init_commands

    # SDK connection diagnostics can contain device-specific values. They stay
    # local to the preflight; errors below report state classes, never identities
    # or secret block contents. init_commands owns and closes its serial port.
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        commands = init_commands(port=port, chip="esp32", before="default-reset")
    with commands:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            esp_idf_check_v1_device_state(commands.efuses, bootstrap, encrypted)
        # Keep the checked connection open through SDK flashing; never reopen
        # the port between state validation and an irreversible bootstrap.
        yield commands.esp


def esp_idf_check_provisioning_files(manifest, data, resolver):
    policy = esp_idf_provisioning_policy(data)
    root = PurePosixPath(manifest).parent
    for offset, filename in data["flash_files"].items():
        if (not filename or PurePosixPath(filename).is_absolute() or "\\" in filename or ":" in filename
                or any(part in ("", ".", "..") for part in filename.split("/"))):
            raise ValueError("Invalid provisioning package filename")
        path = resolver.Rlocation(str(root / filename))
        if not path or not Path(path).is_file() or esp_idf_file_digest(path) != policy["sha256"][offset]:
            raise ValueError("Provisioning input differs from its checked package")
    return policy
