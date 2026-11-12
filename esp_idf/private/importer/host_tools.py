"""Portable process environments and Windows command-line decoding for imports."""

import os
from pathlib import Path
import re
import shlex
import subprocess
import sys


def esp_idf_clean_environment(home, tool_paths=(), *, windows=None, source=None):
    """Keep platform essentials, excluding user package-manager configuration."""
    windows = os.name == "nt" if windows is None else windows
    source = os.environ if source is None else source
    separator = ";" if windows else ":"
    base_paths = []
    env = {
        "HOME": str(home),
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "SOURCE_DATE_EPOCH": "0",
    }
    if windows:
        for key in ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT"):
            value = next((v for k, v in source.items() if k.upper() == key), None)
            if value is not None:
                env[key] = value
        root = env.get("SYSTEMROOT", env.get("WINDIR"))
        if root:
            base_paths = [root + "/System32", root]
        env["USERPROFILE"] = str(home)
    else:
        base_paths = os.defpath.split(os.pathsep)
        env["LC_ALL"] = "C"
    temporary = Path(home) / "tmp"
    temporary.mkdir(parents=True, exist_ok=True)
    env.update(TMP=str(temporary), TEMP=str(temporary), TMPDIR=str(temporary))
    env["PATH"] = separator.join([*(str(p) for p in tool_paths), *base_paths])
    return env


def esp_idf_split_windows_command(value):
    """Decode CRT quoting, preserving backslashes in Windows paths.

    CMake/Ninja commands are inspected, never executed by a command shell.
    CMake's space-delimited shell operators remain tokens delimiting segments.
    """
    result, word = [], []
    quoted, started, index = False, False, 0
    while index < len(value):
        char = value[index]
        if char.isspace() and not quoted:
            if started:
                result.append("".join(word))
                word, started = [], False
            index += 1
            continue
        started = True
        if char == "\\":
            end = index
            while end < len(value) and value[end] == "\\":
                end += 1
            count = end - index
            if end < len(value) and value[end] == '"':
                word.extend("\\" * (count // 2))
                if count % 2:
                    word.append('"')
                else:
                    quoted = not quoted
                index = end + 1
            else:
                word.extend("\\" * count)
                index = end
        elif char == '"':
            if quoted and index + 1 < len(value) and value[index + 1] == '"':
                word.append('"')
                index += 2
            else:
                quoted = not quoted
                index += 1
        else:
            word.append(char)
            index += 1
    if quoted:
        raise ValueError("Unterminated Windows command quote: " + value)
    if started:
        result.append("".join(word))
    return result


def esp_idf_split_command(value, *, windows=None):
    windows = os.name == "nt" if windows is None else windows
    if not windows:
        return shlex.split(value)
    # Ninja wraps compound commands with cmd.exe /C. Its outer quotes delimit
    # the entire shell program rather than one CRT argument.
    wrapper = re.match(
        r'(?i)^(?:"[^"\n]*cmd(?:\.exe)?"|\S*cmd(?:\.exe)?)\s+/C\s+(.*)$', value
    )
    if wrapper:
        value = wrapper[1]
        if value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
    return esp_idf_split_windows_command(value)


def esp_idf_main():
    home, arguments = sys.argv[1], sys.argv[2:]
    environment = esp_idf_clean_environment(home)
    if arguments and arguments[0].startswith("--python-path="):
        # Only an explicit repository-owned metadata backend may enter this
        # process. Inherited PYTHONPATH remains excluded from the clean env.
        environment["PYTHONPATH"] = arguments.pop(0).split("=", 1)[1]
    if arguments and arguments[0].startswith("--macos-deployment-target="):
        version = arguments.pop(0).split("=", 1)[1]
        parts = version.split(".")
        if len(parts) != 2 or any(not part.isdigit() for part in parts):
            raise ValueError("Invalid explicit macOS deployment target")
        environment["MACOSX_DEPLOYMENT_TARGET"] = version
    result = subprocess.run(arguments, env=environment)
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    esp_idf_main()
