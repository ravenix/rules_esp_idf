# Unity Host Validation

[Documentation](../README.md) · [Testing](../testing.md)

## SDK Source And Host Profile

`bazel test //tests/host_testing:esp_idf_unity_core_test` compiles the explicitly
selected SDK's original Unity C source with the regular host C/C++ toolchain.
It executes integer, pointer and SDK error-code assertions with its own `main`.
The private adapter projects only the required declared Unity/esp_common Files
and module-owned host profile. SDK source extraction and firmware/runtime input
closures remain independent. Integer and pointer widths remain compiler-derived.
The profile selects no ESP chip and is not a Linux-target SDK application build.

Executed: ESP-IDF 6.1, Linux x86_64, GCC host toolchain, Bazel 9.3.1;
the test passed on 2026-12-26. This establishes host compilation and assertions,
not SDK application runner, firmware, scheduler or hardware execution.

## Registered SDK Cases

`bazel test //tests/host_testing:esp_idf_unity_registration_test` executes three
original SDK-style registrations: C assertions and hooks plus a C++ registration
retained from an `alwayslink` archive. The private runner uses the selected SDK's
descriptor header and Unity's protected setup/body/teardown execution. The core
library has no `main`; the optional runner supplies it separately. GNU-compatible
constructor and weak-symbol support is required by this host registration path.
Multi-stage, multi-device and SDK heap/reset cases are rejected, and interactive
menus are unavailable. This is host execution, not a Linux SDK application port.

Executed with ESP-IDF 6.1, Linux x86_64 and Bazel 9.3.1 on 2026-12-26:
the core and registration tests passed.

## Selection And Result Checks

`bazel test //tests/host_testing:esp_idf_unity_runner_test` executes compiled SDK
runner fixtures and checks their exit status and parsed JUnit, rather than
matching PASS strings. It covers qualified-name byte-globs (`*`, `?`), exact
bracket-delimited tag intersection/exclusion, Unicode/XML escaping, Ignore
reasons, setup/teardown assertions, empty inventories/selections, duplicate
identities, unsupported staged cases, invalid arguments and rejected sharding.
A premature `exit(0)` fails through the runner's completion guard. A fixture
with 256 failures proves that the process status cannot wrap to success.
The fixture subprocesses are adapter unit checks inside a Bazel test; consumer
test execution remains the normal `cc_test` entry point.

Executed on 2026-12-26 with ESP-IDF 6.1 and Bazel 9.3.1: all nine runner contract
checks passed, as did the registered C/C++ case test with JUnit output.

## Public SDK Capabilities

The core, registration and runner contract checks consume the public
`@esp_idf//testing:unity` and `:unity_main` labels. All three Bazel test targets
passed with ESP-IDF 6.1 on 2026-12-26. The [consumer contract](../reference/build/host-tests.md)
defines optional main, selection, reports and limits. Source lookup creates no
SDK Python/runtime edge, and the original source extraction is reused.

## Related Contracts

- [Component and ordinary C/C++ boundaries](../reference/build/components.md)
- [Feature status](../reference/esp-idf-support.md)
