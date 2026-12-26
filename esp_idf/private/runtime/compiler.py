"""Dispatch only the checked compiler and archiver protocols."""

import json
import os
from pathlib import Path
import sys

from .launch import esp_idf_archive_action, esp_idf_response_action, esp_idf_unit_action


def esp_idf_main():
    operation = sys.argv[1].removeprefix("esp_idf_")
    if operation not in ("build_unit", "build_archive"):
        raise ValueError("Unsupported compiler runtime operation: " + operation)
    recipe, output = sys.argv[2:4]
    bindings = json.loads(os.environ.get("RULES_ESP_IDF_LAUNCH", "{}"))
    role = "ar" if operation == "build_archive" else "cxx" if Path(recipe).with_suffix("").suffix.lower() in (".cc", ".cpp", ".cxx") else "cc"
    if role in bindings:
        kind = "archive" if operation == "build_archive" else "compile"
        identity = Path(recipe).relative_to(bindings[kind]).parts[0]
        directory = Path(bindings["arguments"]) / kind / identity
        names = ("command",) if kind == "archive" else ("before", "after")
        operands = sys.argv[4:]
        if len(operands) % 2:
            raise ValueError("Expected SDK name/File operand pairs")
        pairs = list(zip(operands[::2], operands[1::2]))
        esp_idf_response_action(operation, output, bindings[role], [str(directory / (name + ".rsp")) for name in names], bindings["environment"], macro_files=pairs if kind == "compile" else (), member_names=pairs if kind == "archive" else ())
    else:
        spec = json.loads(Path(recipe).read_text(encoding="utf-8"))
        spec["output"] = output
        {"build_unit": esp_idf_unit_action, "build_archive": esp_idf_archive_action}[operation](spec)
