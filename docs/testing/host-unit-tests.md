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

## Original SDK Example

`bazel test //tests/host_testing:esp_idf_upstream_unity_test //tests/host_testing:esp_idf_upstream_result_test`
executes the original SDK mean implementation, header and TEST_CASE source.
The positive target explicitly excludes `[fails]` and verifies two passing cases;
the result regression checks the unfiltered three-case run has one assertion
failure, nonzero status and no skipped cases. Source/header paths are public SDK
File labels, with ordinary cc_library strip_include_prefix projection.

Executed on 2026-12-26: both targets passed with ESP-IDF 6.1. The standalone
[system/unit_test consumer](../../examples/esp-idf/system/unit_test/README.md)
also passed its positive `bazel test //:unit_test` with ESP-IDF 6.1.1. Both used
Linux x86_64, GCC and Bazel 9.3.1. The original source files are unmodified;
the standalone example has no chip or firmware configuration.

## FreeRTOS Example Interactions

`bazel test //tests/host_testing:esp_idf_freertos_example_test //tests/host_testing:esp_idf_freertos_result_test`
compiles the original queue and task-notification examples with explicitly
declared original SDK FreeRTOS/esp_common headers, Linux port types and a small
test-local profile. The profile chooses no ESP chip. It supplies header settings
and no running FreeRTOS kernel or scheduler. A declared local logging fake handles
only the two macros used by these examples. No CMock or Ruby is involved.

Three positive cases check queue creation failure propagation, queue/task
registration and delay parameters, and receiver-handle forwarding. Three negative
counterprobes deliberately use wrong wait/handle expectations or invoke a task
body operation outside the modeled entry path; each must produce a JUnit failure
and a nonzero process status. Setup and teardown reset the observation state.
Task functions are captured, not scheduled or executed. These checks do not prove
task-loop synchronization, timing, ESP ABI, peripherals or general Linux SDK
application support. Fakes remain bounded fixtures under tests/, not a public
mocking API or SDK header replacement catalog.

Executed on 2026-12-26 with ESP-IDF 6.1, Linux x86_64, GCC and Bazel 9.3.1:
all three positive cases passed; all three negative cases failed as required and
the outer result regression passed.

## Independent Framework And Firmware Composition

`bazel test //tests/host_testing:esp_idf_framework_free_test` executes a C++
consumer with its own main and assertions against the same original mean
library, without Unity. A preprocessor guard rejects leaked Unity settings.
The isolated `//tests/integration:esp_idf_host_testing_native_test` additionally
checks the unfiltered action graph for Unity inputs and builds a native image
from the shared portable sources. Only private fixture copies are editable;
their initial hashes are recorded against the explicitly selected SDK Files.

Executed on 2026-12-26: host C++ and two positive SDK Unity cases passed in an
independent ESP-IDF 6.1.1 consumer. Its firmware built for ESP32-C3, CMake v1,
Linux x86_64, SDK GCC 15.2.0 and Bazel 9.3.1; the ELF retains testable_mean.
The framework-free graph contains no Unity implementation inputs or defines.
Host sources and ESP sources are compiled separately. This representative target
is validation coverage, not a chip support whitelist or hardware acceptance.

## Host And Firmware Cache Isolation

`bazel test //tests/integration:esp_idf_host_testing_cache_test` runs the isolated
native consumer and measures actual local process executions plus the raw
firmware action/input records reported by aquery. The fixture edits private copies only. Filter
and tag selection remain test runtime inputs; adapter and fake sources belong
only to host targets. A production cc_library dependency on the SDK Unity
capability is rejected by Bazel's testonly boundary.

Executed on 2026-12-26 with ESP-IDF 6.1.1, ESP32-C3/CMake v1, Linux x86_64 and
Bazel 9.3.1:

| Change | Observed execution / firmware identity |
| --- | --- |
| Unchanged repeat | Zero local spawns; both host test results cached |
| Name filter or tag selection | No compilation or EspIdf action; all 2,314 firmware action records identical |
| Test-local fake source | Exactly one host compile; no EspIdf action; firmware records identical |
| Host adapter source | Exactly one host compile; no EspIdf action; firmware records identical |
| Shared portable C source | One host and exactly one EspIdfCompile; archive/link/image rerun; no EspIdfConfigure |

Raw identity comparisons include arguments, environment, execution platform,
outputs and complete declared input DAGs; no paths or flags are stripped for the
comparison. These are all configured actions reported by aquery, whose records
do not contain input file contents. Bazel 9.3.1 omits expanded compile/archive
template children from aquery; the execution profiles separately establish their
actual spawns. Equal graph records alone do not prove execution cache hits.
This measures the new host boundary in one representative native
consumer and complements the existing firmware cache regressions. It is not a
claim about every host, SDK version or ESP chip. Reports, logs and execution
profiles are emitted as test outputs, never committed.

## SDK, Bazel And Standalone Qualification

`bazel test //tests/host_testing:esp_idf_host_tests` selects all eight host targets.
`bazel test //tests/distribution:esp_idf_host_archive_test` executes that same suite
from the release archive with explicitly selected development SDK versions. It
forces fresh test execution for each SDK even when source bytes, host compilation
and test action identities are reusable. Every target must produce valid JUnit;
the original SDK positive cases must execute with no skips. This qualification
setting is local to the fixture and does not change consumer test caching.

Executed on 2026-12-26, Linux x86_64 / GCC:

| Source / SDK selection | Bazel | Result |
| --- | --- | --- |
| Module checkout / ESP-IDF 6.1 | 9.0.2 | All eight host targets passed |
| Isolated release archive / ESP-IDF 6.1 | 9.3.1 | All eight targets executed and passed |
| Isolated release archive / ESP-IDF 6.1.1 | 9.3.1 | All eight targets executed and passed |

Both archive selections include the original two positive mean TEST_CASEs, the
unfiltered deliberate SDK assertion failure, three FreeRTOS entry-path cases and
three negative fake counterprobes. Other SDK releases, host compilers/platforms,
full SDK Linux applications and individual consumer-owned frameworks need their
own matching qualification. The [distribution contract](distribution.md)
distinguishes the declared CI matrix from these completed checks.

## Related Contracts

- [Component and ordinary C/C++ boundaries](../reference/build/components.md)
- [Feature status](../reference/esp-idf-support.md)
