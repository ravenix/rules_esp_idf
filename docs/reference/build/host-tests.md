# Unity Host Tests

[Documentation](../../README.md) · [Build reference](../esp-idf-build.md)

## Declare A Host Test

Select the SDK through the ordinary MODULE extension. Its optional
`@sdk//testing:unity` library provides the selected SDK's Unity and TEST_CASE
registration without a `main`. `@sdk//testing:unity_main` adds the noninteractive
host runner and consumes that same library. Both are `testonly`.

```starlark
load("@rules_cc//cc:cc_library.bzl", "cc_library")
load("@rules_cc//cc:cc_test.bzl", "cc_test")

cc_library(name = "logic", srcs = ["logic.c"], hdrs = ["logic.h"])
cc_test(
    name = "logic_test",
    srcs = ["test_logic.c"],
    deps = [":logic", "@sdk//testing:unity_main"],
    size = "small",
)
```

Run `bazel test //:logic_test`. Sources use the SDK's `TEST_CASE` and Unity
assertions. A test source compiled directly into cc_test retains its registration;
a registration-only cc_library needs `alwayslink = True`. Application libraries
do not need blanket whole-archive linking. The host toolchain must support the
GNU-compatible constructors and weak symbols used by this SDK registration path.

## Selection And Results

`--test_filter='*::case name'` matches the qualified `source-file::case-name`.
The framework grammar is byte-based: `*` matches any sequence and `?` one byte;
other characters are literal. Equal file/name identities in the selected
inventory fail as ambiguous. Execution sorts qualified names, independent of
constructor order. Source paths are the compiler's declared source identities.

Repeated `--test_arg=--unity-tag=TAG` requires every exact bracket-delimited tag;
`--test_arg=--unity-exclude-tag=TAG` excludes any matching tag. Filters and tags
intersect and are runtime selection only. Empty inventories/selections and
invalid arguments fail. Tags such as `[fails]` have no implicit result meaning.

The test process exit status is authoritative. Assertion failures fail the test;
Unity Ignore produces a skipped case with its reason. An entirely ignored
selection does not establish a positive workflow qualification. JUnit is written
to Bazel's XML_OUTPUT_FILE with one testcase per executed case and escaped Unity
diagnostics. Large failure counts are normalized to a failure status, and a
premature ordinary exit(0) is rejected. Bazel owns timeouts and repetitions;
sharding is unsupported. No build or dependency installation occurs during tests.

## Host Scope And Framework Choice

The SDK files are projected from the existing explicit source inventory. The
bounded host profile preserves compiler-derived integer/pointer widths and
selects no ESP chip. It is not a full SDK Linux application configuration.
setUp/tearDown may be provided by the test. Ordinary single-stage C/C++ cases
are supported; device/reset/multi-stage/multi-device and SDK heap-hook workflows
are rejected when selected. Interactive unity_run_menu is unavailable.
The adapter keeps Unity's C
setjmp/longjmp assertion lifecycle; it adds no C++ exception adapter or RAII
unwinding guarantee. Use a consumer-selected C++ framework when those semantics
are required. XML case names and diagnostics must be valid UTF-8.

SDK-dependent code needs explicit host headers/configuration and replacement
dependencies. These rules do not automatically make esp_idf_component or CMake
projects host-buildable. Portable cc_library sources can serve a host test and
the existing ESP source bridge, with separate host and ESP compilation/ABI.
Other test frameworks use their normal consumer-owned Bazel dependencies and
entry points. Unity defines and main are never globally injected. CMock is an
optional external generator, not an integrated or qualified module capability.
A consumer choosing CMock must declare its generator/runtime, header/configuration
inputs and generated outputs as ordinary Bazel build dependencies, and compile
the generated mocks as testonly libraries with matching framework/ABI settings.
Generation belongs to BUILD, not the test process or SDK source extraction.
That external integration requires consumer validation; the module supplies no
CMock toolchain, automatic code generation or Ruby installation.
QEMU and hardware execution remain separate unsupported workflows.

## Source And Cache Boundaries

A shared portable source has two compilation owners. Which changes affect host
results, and which may affect firmware? The diagram follows declared dependency
paths; boxes group existing target/action responsibilities rather than introduce
new public rules. The two paths compile separately for their respective ABI.

```mermaid
flowchart LR
    SDK["Explicitly selected SDK source inventory"] -->|"required Unity and descriptor Files"| U["Optional testonly Unity libraries"]
    SDK -->|"existing ESP configuration inputs"| CFG["ESP Configure"]
    P["Declared portable cc_library sources"] -->|"host compilation"| H["Host executable and cc_test"]
    P -->|"ESP source bridge"| C["ESP per-unit compilation"]
    U -->|"explicit test dependency"| H
    F["Declared test-local fakes and host headers"] -->|"host-only inputs"| H
    R["Bazel filter and tag arguments"] -->|"runtime selection only"| H
    CFG -->|"stable projected recipes"| C
    C -->|"ESP objects"| I["Archive, link, image and package"]
    H -->|"exit status and JUnit"| B["Bazel test result and test cache"]
```

A host adapter/fake edit has no dependency path into ESP Configure or compilation.
A shared source edit invalidates the affected unit in both paths; it does not
become a configuration input. Runtime filter/tag changes request test execution
without recompilation. Ordinary test result caching, sandboxing and timeout
handling remain Bazel responsibilities. The [measured cache probe](../../testing/host-unit-tests.md#host-and-firmware-cache-isolation)
checks raw firmware action records and actual process executions separately.

## Related Contracts

- [Host testing decision](../../adr/0022-bazel-native-host-testing.md)
- [Components and ordinary C/C++](components.md)
- [Executed host validation](../../testing/host-unit-tests.md)
- [Public labels](../esp-idf-api.md#public-repository-labels-and-operator-commands)
- [Feature status](../esp-idf-support.md)
