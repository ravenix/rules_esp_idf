"""Distinct encoders for CMake strings, Kconfig paths and GNU response files."""

from pathlib import Path


def esp_idf_cmake_quote(value):
    return (
        '"'
        + str(value).replace("\\", "/").replace('"', '\\"').replace(";", "\\;")
        + '"'
    )


def esp_idf_kconfig_quote(value):
    return '"' + str(value).replace("\\", "/").replace('"', '\\"') + '"'


def esp_idf_write_response(path, arguments):
    """GNU libiberty response syntax, independent of shell/host quoting rules."""
    if any("\0" in argument for argument in arguments):
        raise ValueError("NUL is not representable in compiler arguments")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        "".join(
            '"' + argument.replace("\\", "\\\\").replace('"', '\\"') + '"\n'
            for argument in arguments
        ),
        encoding="utf-8",
        newline="\n",
    )
