"""Compact content fingerprints for repository-owned managed resolution inputs."""

import hashlib
import json
import os
from pathlib import Path
import sys


def _esp_idf_walk_error(error):
    raise error


def esp_idf_tree_fingerprint(root, all_files):
    """Hash metadata/inventory or complete runtime contents without absolute paths."""
    root = Path(root)
    if not root.is_dir():
        raise ValueError("Missing managed input tree: " + str(root))
    digest = hashlib.sha256()
    ancestors = {}
    for directory, dirs, files in os.walk(
        root, followlinks=True, onerror=_esp_idf_walk_error
    ):
        current = Path(directory)
        chain = ancestors.get(current.parent, ())
        resolved = current.resolve()
        if resolved in chain:
            raise ValueError("Cyclic managed input directory: " + str(current))
        ancestors[current] = chain + (resolved,)
        dirs[:] = sorted(name for name in dirs if name not in (".git", "__pycache__"))
        # rules_python may link this cache to a temporary output tree. Once that
        # tree disappears, os.walk classifies the dangling directory link as a
        # file. It remains transient bytecode, excluded exactly like a live cache.
        files = sorted(name for name in files if name != "__pycache__")
        relative = Path(directory).relative_to(root).as_posix()
        digest.update(
            json.dumps([relative, dirs, sorted(files)], separators=(",", ":")).encode()
        )
        for name in sorted(files):
            if (
                not all_files
                and name != "idf_component.yml"
                and not name.startswith(("Kconfig", "sdkconfig.rename"))
            ):
                continue
            path = Path(directory) / name
            contents = hashlib.sha256(path.read_bytes()).hexdigest()
            # POSIX owner/group/other executable bits affect tool/source identity;
            # other permission bits do not change the declared input contents.
            digest.update(
                json.dumps(
                    [name, contents, path.stat().st_mode & 0o111], separators=(",", ":")
                ).encode()
            )
    return digest.hexdigest()


def esp_idf_main():
    request = json.loads(Path(sys.argv[1]).read_text())
    records = [
        (identity, esp_idf_tree_fingerprint(path, all_files))
        for identity, path, all_files in request["trees"]
    ]
    fingerprint = hashlib.sha256(
        json.dumps(sorted(records), separators=(",", ":")).encode()
    ).hexdigest()
    Path(sys.argv[2]).write_text(
        json.dumps(dict(request["identity"], fingerprint=fingerprint), sort_keys=True)
        + "\n"
    )


if __name__ == "__main__":
    esp_idf_main()
