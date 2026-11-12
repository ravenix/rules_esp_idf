"""Dispatch SDK operations before loading configuration/generator adapters."""

import json
import os
from pathlib import Path
import sys


def esp_idf_main():
    operation = sys.argv[1].removeprefix("esp_idf_")
    if operation in ("build_unit", "build_archive"):
        from .launch import (
            esp_idf_archive_action,
            esp_idf_response_action,
            esp_idf_unit_action,
        )

        recipe, output = sys.argv[2:4]
        bindings = json.loads(os.environ.get("RULES_ESP_IDF_LAUNCH", "{}"))
        role = (
            "ar"
            if operation == "build_archive"
            else "cxx"
            if Path(recipe).with_suffix("").suffix.lower() in (".cc", ".cpp", ".cxx")
            else "cc"
        )
        if role in bindings:
            kind = "archive" if operation == "build_archive" else "compile"
            identity = Path(recipe).relative_to(bindings[kind]).parts[0]
            directory = Path(bindings["arguments"]) / kind / identity
            names = ("command",) if kind == "archive" else ("before", "after")
            esp_idf_response_action(
                operation,
                output,
                bindings[role],
                [str(directory / (name + ".rsp")) for name in names],
                bindings["environment"],
            )
        else:
            spec = json.loads(Path(recipe).read_text(encoding="utf-8"))
            spec["output"] = output
            {
                "build_unit": esp_idf_unit_action,
                "build_archive": esp_idf_archive_action,
            }[operation](spec)
        return
    if operation == "build_generator":
        from .producers import esp_idf_generator_action

        spec = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        esp_idf_generator_action(spec, sys.argv[3])
        return
    from .tools import esp_idf_main as esp_idf_tools_main

    esp_idf_tools_main()
