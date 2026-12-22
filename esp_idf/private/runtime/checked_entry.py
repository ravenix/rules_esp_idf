"""Validate an SDK snapshot before dispatching a standard Python binary."""

from pathlib import Path
import sys

from esp_idf.private.runtime.runtime import (
    esp_idf_check_runtime,
    esp_idf_check_snapshot,
)


def esp_idf_check_arguments():
    """Consume the private snapshot prefix without changing operation arguments."""
    if sys.argv[1] == "--runfile":
        _, snapshot, python_version = sys.argv[1:4]
        del sys.argv[1:4]
        esp_idf_check_runtime(snapshot, python_version)
    else:
        snapshot, python_version = sys.argv[1:3]
        del sys.argv[1:3]
        esp_idf_check_snapshot(Path(snapshot).read_text(encoding="utf-8"), python_version)


def esp_idf_main():
    esp_idf_check_arguments()
    # Keep the compiler/archive hot path independent of configuration adapters.
    from esp_idf.private.runtime.entry import esp_idf_main as esp_idf_dispatch

    esp_idf_dispatch()


if __name__ == "__main__":
    esp_idf_main()
