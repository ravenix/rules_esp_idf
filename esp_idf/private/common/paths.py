"""Logical-root expansion and lexical execroot path validation."""

import os


def esp_idf_expand(value, roots):
    for token in sorted(roots, key=len, reverse=True):
        value = value.replace(token, roots[token])
    if "$" in value:
        raise ValueError("Unresolved image path: " + value)
    return value


def esp_idf_path(path):
    value = os.path.normpath(str(path)).replace(os.sep, "/")
    if os.path.isabs(value) or value == ".." or value.startswith("../"):
        raise ValueError("Compile inputs must be execroot-relative: " + value)
    return value
