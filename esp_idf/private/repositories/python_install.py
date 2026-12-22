"""Repository-only wheel installation through PyPA installer's public API."""

import json
from email.parser import Parser
from pathlib import Path, PurePosixPath
import sys
import stat
import zipfile


def esp_idf_check_pure_wheel(wheel, archive):
    """Reject importing host-native source build results into a worker runtime."""
    tags = Path(wheel).stem.rsplit("-", 3)
    metadata_paths = [
        name for name in archive.namelist()
        if name.endswith(".dist-info/WHEEL") and len(PurePosixPath(name).parts) == 2
    ]
    if len(tags) != 4 or tags[-2:] != ["none", "any"] or len(metadata_paths) != 1:
        raise ValueError("Worker source packages require a pure Python wheel: " + str(wheel))
    metadata = Parser().parsestr(archive.read(metadata_paths[0]).decode("utf-8"))
    declared_tags = metadata.get_all("Tag", [])
    if (
        metadata.get("Root-Is-Purelib", "").lower() != "true"
        or not declared_tags
        or any(tag.rsplit("-", 2)[-2:] != ["none", "any"] for tag in declared_tags)
        or any(name.lower().endswith((".so", ".pyd", ".dll", ".dylib")) for name in archive.namelist())
    ):
        raise ValueError("Worker source packages require a pure Python wheel: " + str(wheel))


def esp_idf_install(request):
    from installer import install
    from installer.destinations import SchemeDictionaryDestination
    from installer.sources import WheelFile

    root = Path(request["root"])
    paths = {
        name: str(root / path)
        for name, path in {
            "purelib": "site-packages",
            "platlib": "site-packages",
            "scripts": "bin",
            "headers": "include",
            "data": "data",
        }.items()
    }
    for wheel in request["wheels"]:
        # Keep all archive writes inside this repository, including .data schemes.
        with zipfile.ZipFile(wheel) as archive:
            if request.get("pure_only", False):
                esp_idf_check_pure_wheel(wheel, archive)
            for item in archive.infolist():
                path = PurePosixPath(item.filename)
                if (
                    not path.parts
                    or path.is_absolute()
                    or ".." in path.parts
                    or "\\" in item.filename
                    or ":" in path.parts[0]
                    # ZIP stores Unix mode/type in external_attr's upper 16 bits.
                or stat.S_ISLNK(item.external_attr >> 16)
                ):
                    raise ValueError("Unsafe wheel member: " + item.filename)
        # Package entry-point wrappers are retained as data. SDK commands use the
        # explicitly selected hermetic interpreter through our runtime adapters.
        destination = SchemeDictionaryDestination(
            paths,
            interpreter="/usr/bin/env python3",
            script_kind=request["script_kind"],
            bytecode_optimization_levels=(),
        )
        with WheelFile.open(wheel) as source:
            install(
                source,
                destination,
                additional_metadata={"INSTALLER": b"rules_esp_idf\n"},
            )

    files = sorted(
        p.relative_to(root).as_posix()
        for directory in ("site-packages", "bin", "include", "data")
        for p in (root / directory).rglob("*")
        if p.is_file()
    )
    (root / "inventory.json").write_text(json.dumps(files) + "\n")


if __name__ == "__main__":
    esp_idf_install(json.loads(Path(sys.argv[1]).read_text()))
