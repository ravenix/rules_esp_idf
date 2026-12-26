"""Locate declared ruleset runfiles, with a direct-Python checkout fallback."""
from pathlib import Path
import shutil


def esp_idf_materialize_rules(destination, source=None):
    """Give a nested sandbox regular rule sources independent of outer runfiles."""
    destination = Path(destination)
    shutil.copytree(source or esp_idf_module_root(), destination, symlinks=False,
                    ignore=shutil.ignore_patterns("bazel-*", ".git", "__pycache__"))
    return destination


def esp_idf_module_root():
    try:
        from python.runfiles import runfiles
        resolver = runfiles.Create()
        if resolver:
            marker = resolver.Rlocation('rules_esp_idf/MODULE.bazel')
            if marker and Path(marker).is_file():
                return Path(marker).parent
    except ImportError:
        pass
    return Path(__file__).resolve().parents[2]


def esp_idf_rule_source():
    root = esp_idf_module_root() / 'esp_idf/private/rules'
    return '\n'.join(path.read_text() for path in sorted(root.glob('*.bzl')) if path.name != 'image.bzl')


def esp_idf_bazel():
    """Use the declared binary in Bazel tests and PATH for direct diagnostics."""
    import os
    import shutil
    try:
        from python.runfiles import runfiles
        resolver = runfiles.Create()
        if resolver:
            filename = 'bazel.exe' if os.name == 'nt' else 'bazel'
            path = resolver.Rlocation('esp_idf_test_bazel/' + filename)
            if path and Path(path).is_file():
                return path
            raise FileNotFoundError('Declared ESP-IDF test Bazel runfile is missing')
    except ImportError:
        pass
    path = shutil.which('bazel')
    if not path:
        raise FileNotFoundError('Bazel is required for direct repository regression tests')
    return path
