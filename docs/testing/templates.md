# Action templates and compiler startup

[Documentation](../README.md) · [Topic index](../testing.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Per-Unit Action-Template Regression

```sh
bazel test //tests/repositories:esp_idf_action_templates_test
```

The SDK-free executed regression uses production configuration/planning/template
rules, a hermetic Python tool and synthetic compiler/archive protocols. It checks
automatic first build, individual compiler/archive counts, file-specific action
messages, unchanged reuse, exactly one TU recompilation after a source edit,
source return, dependency grouping and group renaming without member recompilation, ELF-only linking followed by conversion without relinking, a textually
included .c file, adding/removing archive members,
unrelated model and lexical-index metadata, header-only components with empty object
trees, and clean disk-cache replay with a cache hit for every individual object and archive.
It inspects declared compiler inputs, changes one component's compile options
while an independent component remains reusable, and checks file-specific
compiler failures and recovery. The same template is executed with a JSON-only
custom entry to verify its exact original argument count and consume a plan with no response
files. Private capability forwarding selects the response path; public tools
without it retain their original provider fields and JSON behavior. The response path checks
that only each unit/archive's own response Files enter its inputs. Inactive poison sources must
never compile, including after their contents change. A logically equivalent
AND/OR/NOT condition edit reruns configuration while reusing objects and archives;
changing its resolved value activates the deliberately failing branch. This proves scheduling/input/cache wiring; real SDK tests prove
GCC/CMake/link compatibility and resulting image bytes.

`//tests/unit:esp_idf_launch_test` checks quoting, nested response files, argument
and environment order, repeated archive members and lazy imports. An optional
real GNU driver probe compares byte-identical objects and archives through the
JSON and response launch paths, including spaces, Unicode, quotes and backslashes:

```sh
bazel test //tests/unit:esp_idf_launch_test --spawn_strategy=standalone --test_arg=--compiler=/absolute/path/to/selected-sdk-gcc
```

The compiler path must identify an explicitly selected, already provisioned SDK;
the probe never discovers an ambient compiler or downloads another SDK. Without
that argument only the real-driver probe is skipped. The full SDK test exercises
the production response path independently. Runtime tests check one parse/lookup
per active requirement within an invocation, complete repeated worker validation,
version-before-wheel error ordering, missing packages/metadata and platform
mismatches, including cp310/cp312 ABI rejection on the same worker. The runtime
contract matrix uses Python 3.10 and 3.12, the interpreters already declared by
the module. The standalone rules_python default is explicitly 3.12; this default
does not apply when the rules module is a consumer dependency. Abstract binding
tests accept other configured versions without provisioning those interpreters.
Startup or whole-build speed requires separate measurements; tests assert
semantic/cache behavior instead of timing thresholds.

The SDK build/cache probe accepts `--test_arg=--spawn-strategy=local`, as do the
example probes. Both default to sandboxed execution and record the selected mode.
Local execution can validate SDK functionality, ELF contents and executed cache
replay with complete declared tools/runtime; it does not establish input or network
isolation. Use the sandboxed configuration probe, analysis input checks and network
controls for their separate contracts. Explicit `--action-cache` / `--disk-cache`
reuse is reported and must not be presented as an empty-cache first build.

## Compiler Inspection And Startup Measurement

The manual payload comparison reads one explicitly selected compiler distribution
and an immutable rules baseline. It compares complete v1 digests, alternates scan
order and reports CPU/wall time separately. The current inspection must fit the
existing 300-second repository budget; no compiler is executed. Use already
provisioned declared SDK/compiler inputs, not an ambient compiler installation:

```sh
bazel test //tests/support:esp_idf_compiler_benchmark --spawn_strategy=standalone --test_output=all \
  --test_arg=--baseline=/absolute/path/to/baseline \
  --test_arg=--distribution=/absolute/path/to/selected/compiler \
  --test_arg=--sysroot-triple=riscv32-esp-elf --test_arg=--gcc-version=15.2.0
```

`--expected-digest` optionally verifies a previously recorded digest; `--samples`
controls repeated comparisons. This probe uses the standalone inspector runtime,
independently of mutable SDK Python-constraints endpoints.


The explicit benchmark runs both an immutable baseline module and the current
module with the same selected SDK interpreter, lock and package paths. It checks
the complete runtime on every process and replaces only the compiler subprocess
with a no-op. Interleaved fresh processes report guard, launch and total medians
plus all samples. The existing SDK execroot is read-only; recipes, response files
and output parents are test-local.

```sh
bazel test //tests/support:esp_idf_launch_benchmark \
  --test_arg=--baseline=/path/to/immutable/baseline \
  --test_arg=--sdk-execroot=/path/to/selected-sdk/execroot/_main \
  --test_arg=--execution-log=/path/to/recorded/source-edit.json.gz \
  --test_arg=--recipe=/path/to/canonical/unit.c.json \
  --test_arg=--python-version=3.12
```

The log identifies the standard compiler-action binary, its lock/version prefix
and complete worker inputs. The diagnostic reads that runtime's explicit
`runtime.json` and `paths.json`, validates the selected minor, and requires its
interpreter to be among the recorded worker inputs. It does not assume an action
`PYTHONPATH` or parse launcher internals. The baseline must support the JSON compile
protocol. The benchmark emits `launch-benchmark.json` in test outputs.
It measures policy/dispatch overhead, excluding interpreter bootstrap, real GCC,
Bazel scheduling, input checks and sandbox creation. It establishes no complete
build speedup. A plan comparison separately checks canonical recipe/index bytes,
original marker membership and the added response support; extra response-file
serialization belongs to planning's cost.

## Related contracts

- [Architecture decisions](../adr/README.md)
- [Build reference](../reference/esp-idf-build.md)
- [Cache boundaries](../reference/esp-idf-cache-audit.md)
- [Validation and limitations](../testing.md)
