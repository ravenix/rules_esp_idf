# Diagnostics and evidence levels

[Documentation](../README.md) · [Topic index](../testing.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Direct Diagnostics And Evidence Levels

`//tests/unit:esp_idf_security_test` executes SDK V1/V2 signing and verification
against temporary SDK-generated keys. It checks wrong keys, original-payload
binding, public evidence, ambiguous/RAM policy failures and recipe stability under
unrelated metadata edits. No private key is checked in or retained in reports.
`//tests/integration:esp_idf_security_artifacts_test` declares actual Bazel security
actions, key/payload edits and return, unchanged builds and clean disk replay. It
requires key-only/payload-only edits to execute exactly Sign and VerifySignature,
with no configuration, compilation, archive, link or conversion. Executed on Linux x86_64 / Bazel 9.3.1 / SDK 6.1 / ESP32-C5 with SDK V2
signatures: the full integration probe passed. Initial execution ran one security
plan, one sign and one verification. Key/payload edits ran only sign and
verification; unchanged, returns and clean disk replay ran no productive ESP-IDF
processes and restored the original signed bytes. No Configure or firmware
compile/archive/link/conversion executed. This is disk-cache evidence, not
independent RSA signature reproducibility or hardware boot acceptance.

`//tests/integration:esp_idf_native_signing_test` builds independent native
Secure-Boot-V2 app and bootloader configurations with an explicit signing-key
binding. Executed on Linux x86_64 / Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1:
the complete test passed. Key edits ran exactly two Sign and two VerifySignature
actions without Configure/compile/archive/link/conversion or public-key extraction.
An app source-body edit compiled one unit and signed/verified only the app;
bootloader bytes stayed identical. Unchanged, input returns and clean disk replay
executed no productive ESP-IDF processes; replay reported disk-cache hits. The
private key was absent from generic producer recipes. All 60 unit/analysis targets
passed. This does not establish V1 reflash-digest or hardware acceptance.

The manual `//tests/integration:esp_idf_spiffs_test` requests only a configuration's
`esp_idf_native_publication` output group. It builds two versions of declared file
contents, returns to the original bytes and replays clean outputs through a private
disk cache. Actual execution profiles reject compile/archive/link/image processes;
unchanged and replay stages reject productive ESP-IDF processes. Imported resources
remain conservative Configure inputs. This test is declared coverage until an
executed SDK/chip/backend result is recorded; it performs no hardware access.

Executed on Linux x86_64 / Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1: the complete
SPIFFS probe passed. First build executed one Configure, one GeneratorPlan and two
GenerateSources actions (index plus payload). Editing the imported payload repeated
Configure and one payload action; return, unchanged and clean disk replay executed
no productive processes and restored identical bytes. No firmware compilation,
archive, link or conversion executed. This is local disk-cache evidence.

The analogous `esp_idf_fatfs_test` and `esp_idf_fatfs_wl_test` declare raw and
wear-levelling coverage; the latter also declares explicit UTC metadata for native
PRESERVE_TIME. Unit cases reject unbound metadata and verify UTC behavior without
host ctime reads. Executed on Linux x86_64 / Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1: both
complete FATFS probes passed, including explicit PRESERVE_TIME for wear levelling.
Payload edits executed one Configure and one GenerateSources action; unchanged,
return and clean disk replay executed no productive ESP-IDF processes. Published
BINs were restored byte-for-byte, with no firmware compile/archive/link/conversion.
All 59 existing unit/analysis targets also passed on this isolated source snapshot.

```sh
PYTHONPATH=. python3 -m tests.support.image_cache --report-dir /tmp/esp-idf-image-matrix
PYTHONPATH=. python3 -m tests.support.image_cache --bindings-only --report-dir /tmp/esp-idf-binding-matrix
PYTHONPATH=. python3 -m tests.support.multi_chip_check --prepare-only --work-dir /tmp/esp-idf-chip-check --output-base /tmp/esp-idf-chip-output --version 6.1-beta1 --chips esp32s3 esp32c6 esp32p4
PYTHONPATH=. python3 -m tests.support.multi_sdk_check --check-isolation --check-mismatches --work-dir /tmp/esp-idf-sdk-check --output-base /tmp/esp-idf-sdk-output
PYTHONPATH=. python3 -m tests.support.execution_check --prepare-only --work-dir /tmp/esp-idf-worker-check --output-base /tmp/esp-idf-worker-output --execution-host linux-arm64
```

`image_cache` reports configure/generate/plan/link/image/check/package
declarations from aquery. Its report explicitly states that expanded compiler/
archive actions and execution cache hits were not measured. Generic graph-comparison helpers use their synthetic model/parser fixtures; they
do not consume the current public image model schema or establish a per-object
production cache contract. Report raw and normalized comparisons separately,
including every path normalization.

Multi-SDK checks exercise independent source/runtime/project selection and reject
incompatible image/layout provenance. Their ownership assertions use each SDK descriptor's runtime and serving
tool labels, require the selected lock and exclude the other SDK's lock and package
roots. Multi-chip and worker probes inspect configured selection/input
ownership. The permanent foreign-worker test requests an action graph and requires
every productive ESP-IDF action to select its declared worker, while standard
Python launcher preparation can use the import host. Its bounded report retains
the productive action count and selected execution platform. `--prepare-only`
materializes fixtures without claiming a build result.
Cross-worker query checks cannot establish that binaries execute on that worker.
Keep source integrity, selection, analysis, execution, reproducible bytes and
hardware acceptance distinct. Matching query keys omit source contents and do not
prove execution hits. Normalized graph comparisons explain differences but do
not prove raw equality or preservation of existing cache entries. See the
[cache reference](../reference/esp-idf-cache-audit.md).

Generated reports remain outside source control. Hardware acceptance requires its
own environment, device policy and explicit authorization.

## Related contracts

- [Architecture decisions](../adr/README.md)
- [Build reference](../reference/esp-idf-build.md)
- [Cache boundaries](../reference/esp-idf-cache-audit.md)
- [Validation and limitations](../testing.md)
