"""Dispatch SDK operations before loading configuration/generator adapters."""

import json
from pathlib import Path
import sys


def esp_idf_main():
    operation = sys.argv[1].removeprefix("esp_idf_")
    if operation in ("build_unit", "build_archive"):
        from .compiler import esp_idf_main as esp_idf_compiler_main

        esp_idf_compiler_main()
        return
    if operation == "build_generator":
        from .producers import esp_idf_generator_action

        spec = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        esp_idf_generator_action(spec, sys.argv[3])
        return
    from .tools import esp_idf_main as esp_idf_tools_main

    esp_idf_tools_main()
