"""Canonical metadata identities and private adapter diagnostics."""

import json
import sys
import time

from esp_idf.private.common.serialization import esp_idf_digest, esp_idf_file_digest

ESP_IDF_SCHEMA = 8


ESP_IDF_COMPILE_PREFIX = [
    "-U_FORTIFY_SOURCE",
    "-fstack-protector",
    "-Wall",
    "-Wunused-but-set-parameter",
    "-Wno-free-nonheap-object",
    "-fno-omit-frame-pointer",
    "-g",
    "-fno-canonical-system-headers",
]


ESP_IDF_CMAKE_CAPABILITIES = {
    "CMAKE_HAVE_LIBC_PTHREAD": "1",
    "C_COMPILER_SUPPORTS_WFORMAT_SIGNEDNESS": "1",
}


ESP_IDF_TOKENS = {
    "$IDF",
    "$PROJECT",
    "$GEN",
    "$PROJECT_NAME",
    "$PROJECT_VERSION",
    "$PROJECT_IMPORT",
}


class EspIdfDiagnostics:
    """Per-action observations; never part of model or recipe identities."""

    def __init__(self):
        self.seconds, self.calls = {}, {}

    def call(self, stage, function, *args, **kwargs):
        start = time.perf_counter()
        try:
            return function(*args, **kwargs)
        finally:
            self.seconds[stage] = (
                self.seconds.get(stage, 0) + time.perf_counter() - start
            )
            self.calls[stage] = self.calls.get(stage, 0) + 1

    def report(self, operation, **counts):
        print(
            "ESP-IDF diagnostics "
            + json.dumps(
                dict(
                    operation=operation,
                    seconds=self.seconds,
                    calls=self.calls,
                    counts=counts,
                ),
                sort_keys=True,
            ),
            file=sys.stderr,
        )
