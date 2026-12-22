"""Canonical metadata identities and private adapter diagnostics."""

import json
import sys
import time

from esp_idf.private.common.serialization import esp_idf_digest, esp_idf_file_digest

# Origin: importer/model.py writer and esp_idf_validate_model reader.
# Rationale: Module-owned model revision 8; SDK releases cannot redefine this wire format.
ESP_IDF_SCHEMA = 8

# Origin: SDK components/esp_app_format/include/esp_app_desc.h esp_app_desc_t.
# Rationale: Fixed 32-byte project/version ABI includes NUL; keep the wire contract explicit.
ESP_IDF_APP_DESCRIPTOR_TEXT_BYTES = 32


# Origin: Bazel GCC baseline policy, prepended in importer/cmake.py.
# Rationale: Uniform diagnostics/debug/stack policy for image actions; actual SDK flags follow.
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


# Origin: CMake FindThreads and SDK Mbed TLS CHECK_C_COMPILER_FLAG.
# Rationale: Metadata-only GNU/SDK adapter: SDK supplies pthread, GNU supports this warning; no target try_compile.
# FindThreads is satisfied by the SDK pthread component, not a claim that the
# early compiler sysroot alone links pthread. The Mbed TLS GNU warning probe is
# seeded for the supported GNU SDK drivers. Unknown probes still fail explicitly.
ESP_IDF_CMAKE_CAPABILITIES = {
    "CMAKE_HAVE_LIBC_PTHREAD": "1",
    "C_COMPILER_SUPPORTS_WFORMAT_SIGNEDNESS": "1",
}


# Origin: common/paths.py expansion and importer/ninja.py normalization.
# Rationale: Closed module wire vocabulary; new roots require matching producers/readers.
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
