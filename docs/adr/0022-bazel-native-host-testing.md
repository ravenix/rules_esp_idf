# ADR 0022: Bazel-Native Host Testing With Optional SDK Unity

## Status And Scope

Accepted. The module provides SDK-bound Unity host capabilities through ordinary
Bazel C/C++ libraries. Bazel test execution is authoritative. This decision
extends the declared source bridge in [ADR 0004](0004-ordinary-cc-dependencies.md)
and preserves the acquisition, configuration, worker and cache boundaries in
[ADR 0001](0001-independent-rules-module.md),
[ADR 0008](0008-repository-cache-boundaries.md) and
[ADR 0011](0011-execution-tool-cache-boundaries.md).

## Ownership And Public Contract

Consumers declare native `cc_test` targets. The selected SDK facade exports two
optional, testonly capabilities: `@sdk//testing:unity` provides the selected SDK's
original Unity implementation, assertion headers and SDK TEST_CASE registration;
`@sdk//testing:unity_main` supplies a noninteractive runner linked against that
same library. The core library owns no main. There is no additional public BUILD
rule, MODULE extension or test provider. Merely selecting an SDK does not build
or run Unity, resolve its Python runtime, or add a host test to a firmware target.

The module projects only explicitly required Files from the selected SDK's
existing declared source inventory. SDK descriptor/header ABI remains SDK-owned;
there is no copied descriptor definition or independently pinned Unity download.
Missing required SDK sources fail explicitly. The small host profile selects no
ESP chip and retains compiler-derived integer/pointer widths. It is not a full
ESP-IDF Linux-target sdkconfig. The host toolchain must support the GNU-compatible
constructors and weak symbols already used by this registration path. Other host
compilers/platforms need matching qualification; SDK source registration alone
is not an executed compatibility result.

A consumer may provide its own main, hooks and reports with the core library, or
use another framework through normal consumer-owned Bazel dependencies. Unity's
configuration propagates only along explicit framework dependency edges. It must
never enter unrelated host targets or the ESP source bridge through global
flags. Registration-only libraries use ordinary `alwayslink` where needed; no
blanket whole-archive policy is introduced for application libraries.

## Execution And Failure Semantics

The optional runner collects SDK registrations, validates descriptors, selects
cases and sorts qualified source-file/name identities independently of constructor
order. Its runtime filter is Bazel's TESTBRIDGE_TEST_ONLY with the documented
byte-glob grammar; explicit tag arguments intersect that filter. Empty inventory,
empty selection, ambiguous selected identities, unknown arguments and unsupported
selected device/staged/heap-hook cases fail. Interactive SDK menus are unavailable.

Unity owns protected setup/body/teardown assertions, Ignore and their counters.
The adapter converts results into normalized process status and writes escaped
JUnit to Bazel's XML_OUTPUT_FILE. Assertion failures cannot become success through
counter-to-exit-code truncation. An ordinary premature exit(0) is rejected by a
completion guard. Bazel owns process invocation, test result caching, timeouts,
crash reporting and repetition. Sharding is unsupported; an all-skipped selection
does not qualify a positive workflow. Complete grammar, error and reporting rules
live in the [host test reference](../reference/build/host-tests.md).

Tests execute the already-built host binary. They do not invoke idf.py, CMake,
Ninja, Bazel builds, package installation, flashing or hardware discovery. The
adapter is a test runtime dependency, not a nested build orchestrator. Integration
probes under tests/ may run isolated nested Bazel builds to validate this contract;
those probes are distinct from a consumer's cc_test runtime.

## Host Dependencies And Example Fakes

Portable application sources may be declared once as ordinary cc_library inputs
and compiled independently for host tests and ESP firmware. Host objects, libc,
SDK configuration and ABI do not cross into firmware. Nonportable SDK-dependent
sources require explicitly declared host headers, configuration and replacement
dependencies. There is no automatic conversion of esp_idf_component, imported
CMake projects or arbitrary ESP SDK test applications into host executables.

The module's FreeRTOS example fixtures use original selected SDK declarations and
unchanged queue/notification example sources with small local fakes. Their state
is reset per case, and unmodeled task-body operations fail. These fixtures observe
entry-path calls, arguments, error propagation and handle forwarding. They do not
schedule tasks, emulate an ESP, reproduce timing or establish kernel correctness.
Fakes and diagnostic probes stay under tests/ and are not a public mocking API or
an SDK header replacement catalog. Positive original SDK cases and deliberate
negative counterprobes are required evidence, rather than generated placeholder
tests or successful compilation alone.

CMock is an optional consumer-owned external generator. It is neither necessary
for Unity nor integrated, installed or qualified by this module. GoogleTest/gMock
and other frameworks likewise remain ordinary consumer choices. The independent
C++/own-main regression proves that Unity is optional without adding a framework
dependency to the module. QEMU remains not yet supported; hardware execution and
pytest-embedded/device orchestration have separate unsupported boundaries.

## Cache And Phase Boundaries

Host libraries and cc_test actions are separate from ESP configuration, per-unit
compile/archive templates, link, image conversion and publication. Filters and
tags change runtime test selection only. Host fake or adapter edits may rebuild
their host compilation/link/test closure but must leave firmware actions and
their complete declared input graphs unchanged. A shared portable source edit
must invalidate its affected host and ESP units without forcing configuration.
SDK source extraction is reused; the bounded projection does not create another
SDK copy or introduce Python/tool inventories into host compiler inputs.

The [source and action boundary diagram](../reference/build/host-tests.md#source-and-cache-boundaries)
explains how one declared source serves independent host and ESP paths. Existing
productive BUILD-only network restrictions, live repository resolution and
machine/ABI/libc isolation remain in force. Reports, logs, profiles and generated
outputs stay outside version control.

## Validation And Alternatives

[Executed host validation](../testing/host-unit-tests.md) records the exact SDKs,
Bazel versions, Linux host, original SDK cases, local fake limits and native ESP
consumer. Cache probes compare raw firmware action records and full input DAGs
and separately measure actual local spawns and cached test results. Unchanged
repetition, runtime selection, fake edits, adapter edits and a shared-source edit
exercise the different invalidation boundaries. Production dependency rejection
checks testonly; it does not substitute for positive execution. Standalone archive
validation executes the same suite from extracted sources with explicit SDK
selections. Representative ESP validation does not establish a chip whitelist or
require a test for every compatible chip.

A new wrapper test rule would duplicate Bazel's native C/C++ execution interface
and complicate framework choice. Integrating a full SDK Linux build would add a
separate configuration/toolchain contract that these portable tests do not need.
Hardware flashing, device orchestration and QEMU would widen runtime ownership
without improving this host-only boundary. A built-in CMock/Ruby toolchain or
GoogleTest dependency would couple independent consumer choices to the SDK
adapter. The selected design retains the narrow SDK registration bridge and
uses native Bazel composition for all other test ownership.
