# Testing rules_esp_idf

All permanent tests, fixtures and diagnostics live under `tests/`. Run commands
from the standalone module root. Agents and CI may build, test and query;
`bazel run`, flashing and hardware access require explicit task authorization.
Nested test invocations use isolated temporary workspaces/output bases. They do
not modify an embedding application's checkout or a shared SDK extraction.

## Current Validation Scope

Named unit and SDK-free Starlark analysis suites validate native/direct-import
projects, independent defaults/Kconfig inputs, actual imported metadata, static
image output paths, chip transitions, source catalogs and exact publication
proofs. They check config-owned table sharing, separate layout/compatibility
boundaries, the facade bootloader without application CSV/config outputs, and raw data's
explicit layout requirement. Partitions expose only proofs and original File
handles; packages bind those proofs, including single-partition OTA publication.
Source-selection defaults on a bootloader require no CSV resource; physical and
security mismatches still fail. Unit adapters validate independent SDKCONFIG
preparation and publication of actual native Kconfig outputs against their model.

The independent repository, distribution, Real-SDK and cache-replay suites below
are separate validation scenarios. They are not part of the unit/static validation
of this architecture. Their fixtures are maintained with the public API; executed
cache hits, cold-start behavior, enforced network isolation, native SDK compatibility
and hardware behavior require explicit runs and retained evidence. Existing SDK or
cache results do not validate a different action/input definition.

Test consumers use ordinary rules_python 2.5.0 registry selection. Test-only pip
hubs provide pinned Jinja2/MarkupSafe/packaging; SDK catalog units use the selected
SDK Component Manager with network methods mocked. No consumer copies a Python
archive override. Operator tests mock every hardware write.

The canonical source-index/link projections in ADR 0016 have separate validation
scope. Unit checks cover closed SDK-index merging without access to original SDK
Files, index completeness, stable bodies vs changed directives/membership, exact
factored File unions and arbitrary-suffix linker references with opaque fallbacks.
The SDK-free fixture covers macro includes, forced configuration headers, comment
image reuse, native membership/options, legacy JSON and clean replay. Compilers
retain complete original input unions, including unused configuration definitions.
Optional real GCC launcher tests compare the response-file and JSON paths.

The structure suite enforces adjacent `Origin:` and `Rationale:` annotations for
named Python/Starlark constants in production and test code. This checks coverage,
not the truth of an annotation. It also checks the shared analysis/runtime Kconfig
work budget. Publication tests vary the SDK parser's table size, exercise old/new
type inventories and reject incompatible enum values or invalid geometry. Frozen
ELF/archive fingerprints verify that library-derived enum values preserve the
existing serialized contract. See [ADR 0017](adr/0017-traceable-constants.md).

## Small Contract Suites

```sh
bazel test //tests:esp_idf_unit_tests //tests/analysis:esp_idf_analysis_tests
bazel test //tests:esp_idf_repository_tests //tests/distribution:esp_idf_archive_test
bazel build //docs:esp_idf_api //tests/distribution:esp_idf_release
```

Unit tests cover CMake v1/v2 protocols, shared snapshot validation, indexed
inventories, distinct quoted/directive lexical projections, textual include suffixes
and relative edges, source/flag/link recipes, generators and producer errors, canonical
serialization, Kconfig/manifest conditions, compiler payloads, runtime guards,
image/size policies, archive member names and relocatable archive indexes. Frozen
v1 payload digests cover ELF32/64, both byte orders, REL/RELA/group references,
NOBITS/vendor section types and GNU/BSD/duplicate archive members. Ten harness
variants check complete file membership and rendered contents with explicit workspace/
adapter-root substitution; these substitutions do not establish raw action equality.
Strict Jinja2 rendering preserves foreign CMake/assembly variables, ordered byte
directives and final newlines, and rejects missing values and undeclared entry paths.
Both backends expose the same macro names; document names share one version-directory
convention. Structure tests enforce module-level namespaces and ordinary Python
method names without method/state collisions. Test rendering uses a development-only
pip.parse hub containing reviewed, hash-pinned Jinja2/MarkupSafe and packaging
wheels for Python 3.10 and 3.12; its checks need no live SDK snapshot. Binding units
check complete FilesToRunProvider inputs, rejection of undeclared interpreters,
static checked-entry argument forwarding and preservation of worker/SDK provenance.
The source wiring and unit checks do not establish native launcher, sandbox or
cache replay behavior of the rules_python 2.5.0 tool closure; those need the separate
repository/analysis and SDK suites.
Launcher tests keep graph, generator, template and ELF parser imports off the per-unit
path. Source distribution tests carry templates into standalone archive consumers.
The source-input regression exercises 200 units with a shared cyclic/macro header
scope and asserts bounded graph work, one read per new body and shared set hashing.
It checks ordered search-context isolation, declared-inventory/walk equivalence,
configuration index reuse and exclusion of adapter metadata from compile inputs.
These are deterministic scaling/completeness assertions, not wall-clock speed claims.

Declared-File unit tests cover external Plugins-style `includes = ["include"]`,
nested headers/filegroups, repository identities, source/generated projection
order, ambiguous directories, package/dot/parent fallback, invalid paths and
case-sensitive translation-unit classification. Binding tests check internal
headers never become units/public headers, unchanged native Configure projection,
complete indirect/macro public-header inputs and unique internal requests for primary outputs
for repeated operations and trees. Pure Starlark unit coverage executes the
projection helper without an SDK. These checks do not establish real compiler
lookup, sandbox input completeness, generated-producer scheduling or cache hits;
those require the separate analysis and executed integration/repository suites.

Kconfig-condition tests consume actual programs emitted by the public Starlark
helpers and exercise nested equals/all_of/any_of/not_, typed scalar equality, empty
identities, preliminary unknown truth tables, strict final unknown diagnostics,
inactive parents, independent active paths and malformed/bounded programs. Analysis
rejects malformed postfix programs before execution and checks SDK standard CSV
membership without extra project-resource bindings.

Execution-backend tests cover nested dependency groups, contextual builtin aggregate
selection, group-private consumption, public/local native interfaces, original manifest
scopes, ordinary-library
quote/system includes and local defines, selected SDK closure, C++ standards,
owned link options, archive grouping and optional-branch exclusion.

Starlark analysis tests exercise the production public rules against SDK-free
fixtures. They cover provider graph collection, manifest/import declarations,
configurable dependencies, module command selection, normalized direct/selected
package and local runtime paths, missing selections, shared/distinct chip instances,
independent config/default inputs, direct imported project descriptors, shared
config-owned layout handles, missing-chip diagnostics and static ELF/MAP/BIN
providers. Configure excludes native source bodies, and image compiler/link
inputs exclude placement layouts. Cross-config compatibility outputs contain a
proof without a synthetic table. Unit tests check actual imported metadata and
requested-version mismatches, independent imported SDKCONFIG preparation,
publication of actual native Kconfig outputs, producer equality, non-OS settings/
security/custom-CSV mismatches and package revalidation of all proof bindings.
These small suites do not execute firmware or SDK integration builds.

CI runs the small suites on Bazel 9.0.2 and 9.3.1, including the selected pinned
binary in nested tests. The compatibility regression builds the rules_python
interpreter with a fresh repository-contents cache, removes its original output
base and replays that cache in a second output base. This checks the interpreter
relocation needed by isolated consumers.

Publication tests cover explicit membership, multiple application/data entries,
automatic native OTA inclusion/deduplication, empty native indexes, conflicting
explicit/native placements, automatic primary table inclusion, binary/model/table evidence, incompatible settings, size
limits, overlap, duplicate placement and partition names matching manifest fields.

RAM artifact units cover the explicit resolved-mode opt-in, rejection of a
matching flash size policy, preserved SDK conversion arguments and stamp helpers,
and missing/ambiguous or unsupported producers. Publication units reject RAM
image/layout compatibility and placement with both complete and absent flash
settings, and reject a RAM model substituted after a flash placement proof was
created. These checks are available through
`//tests/unit:esp_idf_build_system_test` and
`//tests/unit:esp_idf_publication_test`. They do not establish native RAM linking,
BIN loading, runtime memory sufficiency or compatibility across SDK/chip/backend
combinations; those require a separate Real-SDK scenario and hardware validation.

Repository tests use tiny fake SDK/tool archives for actual provisioning rules,
selection, complete tree watches, directory additions and restart/cache behavior.
They check release/adapter/host validation, explicit local host policy, source
exports and checkout immutability. Foreign-worker consumers declare `platforms`
directly for their OS/CPU constraint labels. Foreign-host analysis uses deliberately
nonfunctional binaries: selection there is not execution evidence. Shell archive
fixtures declare Linux x86_64 compatibility; portable parser/runtime unit tests
have no such restriction. SDK-free suites can download Bazel dependencies but do
not download a complete ESP-IDF SDK.

The tool-cache probe requests the compiler payload repository alongside both SDK
bindings. A poisoned inspector must fail and recovery must succeed without changing
physical archive stamps. Querying only cached downstream toolset files does not
establish execution of the separate inspection repository.

The release regression can reuse verified dependency downloads with
`--test_env=RULES_ESP_IDF_TEST_REPOSITORY_CACHE=/path/to/cache`; guarded queries
still disable new downloads. A separate live constraints case checks the actual
pinned upstream bytes. A changed mutable URL must fail integrity validation,
rather than silently replacing a reviewed pin.

The archive consumer uses `archive_override` from another workspace and public
BUILD rules. It builds synthetic foreign component exports, checks foreign package
boundaries and verifies original BUILD files are unchanged without accessing the
source checkout. Release artifacts include standalone sources, docs, tests and
fixtures; they exclude generated locks, reports, credentials, pycache and outputs.

## Network Isolation And Controls

```sh
bazel test //tests/repositories:esp_idf_network_policy_test
```

The Linux x86-64 regression uses a reachable TCP listener on the host's non-loopback
interface, not an Internet service. Its first nested Bazel command builds an image
with empty output/download/action caches and disabled repository-contents reuse.
Bazel can provision dependencies while productive subprocesses cannot reach the
listener. Synthetic configure/generate/plan/link/image entries and the child
compiler/archive driver all attempt the connection. The test requires actual
execution of all eight stage mnemonics, including expanded templates.

For each mnemonic, a separate control removes only its `block-network` execution
requirement, disables disk caching and requires the deliberately poisoned operation to fail because it can
reach the listener. These controls also verify propagation through action templates.
The test forces `linux-sandbox` with default networking enabled, so unrelated default
disconnection or a processwrapper fallback cannot masquerade as enforcement.
The host must permit Linux user/network namespaces and have a non-loopback route.

This proves the local external-network boundary and child-process inheritance for
these stages, not arbitrary platform/remote isolation or a full SDK. Sandbox-local
localhost is permitted. The real-SDK build/cache probe exercises productive policy
with CMake, generators, size checking and packaging. The explicit SDK network test
poisons an imported component with both CMake `file(DOWNLOAD)` and an
`execute_process` Python connection, then verifies each with its own reachable
control after removing only Configure's restriction and disabling disk caching:

```sh
bazel test //tests/integration:esp_idf_network_test
bazel test //tests/integration:esp_idf_network_test --test_arg=--build-system=v1
```

It builds real checked application/bootloader images twice and asserts unchanged
reuse and zero productive listener connections. The test is Linux x86-64 and manual;
its moving constraints feed the generated snapshot while immutable SDK/tool
downloads retain integrity verification. Only executed combinations establish native compatibility. Repository/integration test harnesses deliberately
retain `requires-network` for their nested provisioning. Remote transport remains
separate; `--repository_disable_download` alone cannot block repository subprocesses.
Policy/environment/runtime changes can invalidate actions broadly; measure subsequent
steady-state reuse separately from implementation-upgrade invalidation.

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

## First-Build And Manifest Contracts

The public build-configuration initialization regression starts with
`bazel build //:configuration --@rules_esp_idf//:chip=fixture` in a fresh workspace/output base with empty declared
repository and action caches. No generated lock or preparatory command is needed.
SDK-free providers and a real native Python toolchain invoke a synthetic configure
backend, which must produce model/tree artifacts. Unchanged, server-restart,
changed-default and return builds verify initialization, invalidation and reuse.
The same regression builds a derived declaration through three images in two
chip contexts: each chip configures its source and consuming config once, while same-chip images
share those configure outputs. A successful run establishes public action wiring, not real
CMake/SDK compatibility or linking.

Manifest tests exercise configuration-independent raw candidate discovery and the
SDK's production offline solver. Conditional ^1/^2 alternatives, backtracking,
inactive roots, transitive overlays, version conflicts, overrides and require:no
have distinct assertions. Poisoned registry access verifies offline behavior.
The component catalog acquires registry/Git/local candidates only from declared
roots/edges; SDK/default/Kconfig selection remains in BUILD. Neutral declarations
without catalogs leave SDK acquisition unvisited.

The managed-input fingerprint regression uses a synthetic SDK, over a thousand
files and a native Python interpreter. Its first command is a build with empty
declared caches. It checks compact extension inputs, complete runtime/metadata
watches, source-body reuse, membership changes and server restart behavior.

```sh
bazel test //tests/unit:esp_idf_component_catalog_test //tests/unit:esp_idf_managed_components_test //tests/unit:esp_idf_managed_inputs_test //tests/repositories:esp_idf_managed_manifest_analysis_test //tests/repositories:esp_idf_managed_inputs_test
```

Upstream series constraints are moving resources. Their local repository records
observed bytes/digest without a fixed catalog integrity; a new server refreshes
selected constraints before resolution. Controlled fixtures must change the served
bytes and verify snapshot propagation, fatal unavailability and independent SDK
extraction specifications. SDK/tool archives remain hash-pinned and mismatches fail.

## Python Provisioning Checks

Direct units cover SDK composition, catalog-derived static host bindings, explicit
SDK versions/pairs, bridge canonicalization and rejection, runtime guards and
public-API contracts. Structure checks compare catalog Python versions with static
MODULE toolchain declarations/host imports, runtime test versions and suite
membership. Python 3.12 remains a bootstrap requirement independently of catalog
entries. Production and API extraction share the SDK schema. Buildifier and static
declaration checks complement these units.
Neither static parsing nor fixture definitions establish Bazel analysis or
executed provisioning/cache behavior.

For a unit-only validation, use already available Python 3.10 and 3.12 interpreters
with the reviewed `packaging==25.0` test dependency. Use explicit executable and
package import-root paths when these are supplied by an existing rules_python
installation. The commands below do not acquire packages, invoke Bazel or build
an SDK:

```sh
python3.10 -B -m unittest tests.unit.runtime_test tests.unit.sdk_contract_test tests.unit.structure_test
python3.12 -B -m unittest tests.unit.runtime_test tests.unit.sdk_contract_test tests.unit.structure_test
```

The Bazel unit suite is a separate scope: some unit targets depend on
`@esp_idf_runtime//:flash` and can trigger real SDK Python provisioning. Repository
tests invoke nested Bazel commands even when their SDK descriptions are tiny.
Run them separately when provisioning/restart/cache execution is in scope. The
query-only release suite also specifies actual local SDK version selection,
explicit failure for unmapped local series, statically bound version overrides
and direct SDK binding overrides. Its poisoned interpreter label verifies
that reading selection metadata must not execute Python; these fixture definitions
need separate execution too:

```sh
bazel test //tests/unit:esp_idf_sdk_contract_test //tests/unit:esp_idf_runtime_test //tests/unit:esp_idf_bindings_test //tests/unit:esp_idf_structure_test //tests/unit:esp_idf_host_tools_test //tests/repositories:esp_idf_python_repositories_test //tests/repositories:esp_idf_python_indexes_test
bazel build @esp_idf_runtime//:action_tools
```

The Linux repository regression uses tiny `legacy` and `current` SDK descriptions,
Python 3.10/3.12, distinct packaging pins, an explicit legacy Jinja2 constraint,
a future sdist and a same-host worker. Package expectations are fixture data,
independent of interpreter-version conditionals. The consumer's unversioned test
retains its 3.10 default while the current SDK uses 3.12; a separate legacy test
selects 3.10 against an incoming 3.12 Python setting. This preserves explicit
selection in both directions without a third interpreter. The regression
counts real uv invocations: accessing one SDK resolves only that SDK; accessing a
worker also visits its matching import base; unchanged commands on one server
reuse their result. An unused SDK has invalid requirements and an incompatible
checker and must remain unvisited. A failed SDK must not block its sibling.

It checks live restart refresh under `--lockfile_mode=error`, direct runtime
access, stable snapshot/package materialization, same-command pin updates,
backend-only sdist invalidation and failure after a transitive requirements edit.
The local entry explicitly refreshes before cacheable runtime validation, including
query-only descriptor access. This regression disables contents caching because
it deliberately edits a backend in its private output base. A second output base
must produce equal locks and package BUILD contents. These identity checks do not
measure source-wheel reproducibility, remote cache hits or wall-clock speedups.

The local Simple API regression serves deterministic tiny wheels, including the
declared packaging test dependency, Jinja2/MarkupSafe resolver fixtures and separate
non-executed native-tagged fixtures for x86_64/aarch64 worker selection. It
checks SDK index propagation through uv and pip reports, poisoned host index
variables, valid-lock refresh, index/version switching and unavailable selected
versus unused indexes. Bazel downloads only artifacts with SHA-256; no downloader
rewrite is required for hash-bound loopback HTTP fixtures. Both regressions use the
actual SDK-owned pipeline without consumer package/runtime forwarding files.
The multi-interpreter regression also executes a same-host worker runtime containing
the SDK-locked future source build. The foreign-worker SDK analysis exercises real
esptool source-wheel provisioning alongside worker-specific native wheels. Unit
checks reject platform-bound source-wheel filenames, metadata and native-library
payloads, and cover stable binary/backend/source projections and complete runtime
inputs. A unit-only result makes no native SDK, repository replay, action-cache,
remote worker, Windows execution or hardware acceptance claim.

The temporary rules copy omits the development-only SDK declarations; only Python/tool/package
distributions need network access. Nested workspaces/output bases are removed by
the test. The action-tools build checks the real SDK Python graph without image
compilation. Additional SDK builds require a relevant failure or an affected native
image contract.

## Independent Migration Projects

```sh
bazel test //tests/repositories:esp_idf_example_archive_cache_test
bazel test //tests/integration:esp_idf_examples_test --local_test_jobs=1 --test_timeout=7200
```

The local HTTP archive regression exercises the supported independent-source
alternative, not a second download required by these examples. It checks shared
download bytes across independent modules, then contents reuse after deleting
producer output bases with an empty download cache and unavailable origin.
`//tests/repositories:esp_idf_releases_test` also checks that the public source
alias resolves to the selected SDK's existing repository, including real File
labels for repository-side consumers. Neither fixture compiles a real SDK.

`//tests/unit:esp_idf_examples_contract_test` parses the nine standalone MODULE/BUILD
files without invoking Bazel. It checks source aliases, explicit chip settings,
local target references, normal target selection, publication names and complete
owned release inputs. Resource binding/generator/planning unit tests cover regular
generated inputs, symbols, NUL/length, collisions, dependency diamonds, local
interfaces and SDK optimization flag preservation. These are not real image builds.

The manual real-SDK suite copies one example at a time from the release archive,
replaces its development rules selection with the reviewed archive override, and
builds without parent/sibling project files. Default SDK/chip/system are
6.1/ESP32-C6/v2. The suite checks packages, production/disabled variants, unchanged
hashes, resource bytes/lengths, plugin retention and disabled symbol exclusion.
Artifact inspection uses the published `factory_partition` Files: cached intermediate
image outputs need not be materialized. Original sources come from the explicitly
selected SDK source repository; no second source archive is requested.

File-serving and plugin probes copy only their mutation inputs into the private
project, rewrite the corresponding BUILD references, establish a rebound baseline,
then edit and restore them. They never mutate the SDK tree. Logs distinguish actual
execution from disk/remote cache hits. Every stage retains compact execution logs
with complete input inventories and an unslimmed profile identifying actual local
processes. A per-invocation nonce prevents an
explicitly warm cache from satisfying an edit before it executes.

Select one case, for example
`bazel test //tests/integration:esp_idf_example_plugins_test`.
Each project has a separate timeout/output base. `--test_arg=--repository-cache=...`
requests warm verified-download reuse; `--test_arg=--disk-cache=...` retains action
results; `--test_arg=--report-dir=...` retains reports outside the checkout.
`--test_arg=--spawn-strategy=local` is a recorded diagnostic alternative to default
sandboxed execution and supplies no process-network-isolation evidence.

Direct unit coverage of the local-interface/resource API and SDK source alias does
not establish that this source revision passes the real-SDK matrix. Full native
execution and the distribution/API builds require their separate Bazel checks.
The file-serving and plugin cache regressions enforce these boundaries after
binding mutation inputs into their private project:

| Private fixture edit | Required boundary |
|---|---|
| HTTP application source | No Configure; exactly one compiler action. |
| HTTP favicon payload | No Configure; exactly one resource producer. Complete candidate scopes can also invalidate the generated assembly and its C owner. |
| Plugin linker fragment | No Configure or compiler actions; link work executes. |
| Restored source/resource/fragment | Baseline image hash returns without compiler execution. |

The file-serving fixture's recorded favicon change executes one resource producer
and two compiler actions: its generated assembly and the C owner whose conservative
candidate scope declares the payload and embedded assembly. Restoring either the
C source or favicon recovers the baseline image through cache hits without compiler
execution. The tests distinguish actual spawns from cached records. Assertions and
retained execution logs establish fixture behavior for the selected revision, SDK,
chip, lifecycle and spawn strategy; they are not universal action budgets.

Shared SDK source reuse does not promise cross-project object sharing, offline
Python resolution, worker execution or hardware acceptance. Changes inside mutable
SDK trees retain their broader Configure invalidation boundary. Implementation
upgrades may invalidate complete runtime/tool-dependent actions even when models
are equal; measure steady-state edits separately.

### OTA Size Equivalence

The standalone Wi-Fi/debug publication profile derives three 1.25 MiB slots
from the original two-OTA CSV, whose application slots are 1 MiB. Package bounds
and overlap checks remain mandatory. This explicit profile is not evidence of
size equivalence with a matched upstream CMake build. The original layout requires
its own package validation before the derivation can be removed.

SDK `Kconfig` defaults to debug optimization. The original OTA `sdkconfig.defaults`
selects 4 MiB flash and two OTA slots, not size optimization. Its `sdkconfig.ci`
selects size optimization and TLS-client-only but also Ethernet and modified OTA
checks. Loading it wholesale would change the selected application profile.
Native C/CXX/ASM compilation uses imported SDK application/per-component options;
ordinary source-bridged C++ libraries separately follow Bazel compilation mode.
Unit checks exercise native `-Og`, `-Os`, `-O2` and `-O0` preservation in all three
languages, not resulting flash consumption.

Before removing the layout derivation:

1. Match SDK source integrity, compiler, chip, CMake lifecycle, effective Kconfig,
   managed versions and enabled connection modes between original and native builds.
2. Compare full compile/link arguments and ordering, including optimization,
   function/data sections, GC, forced symbols and scoped whole-archive requests.
3. Compare active components with the original minimal-build request. A catalog
   entry is availability, not an instruction to link every SDK component.
4. Attribute differences through map files, retained archive members and
   flash-loaded sections; ELF debug/file size is not image flash consumption.
5. Fix a demonstrated adapter/profile discrepancy. If the matching original debug
   profile also exceeds 1 MiB, choose and document an explicit size profile.
6. Require a package build with the original CSV and unchanged bounds/overlap
   checks before removing `example_partitions.bzl`.

The comparison remains an explicit outstanding SDK validation obligation. Neither
larger partitions nor an unconditional global size flag resolves its cause.

## Image Fixture And Coverage

`tests/fixtures/image/` is a standalone public consumer template materialized
by `tests/support/image_fixture.py`. Its BUILD/MODULE templates become ordinary
files in an isolated workspace. It contains Factory/OTA configurations, a
bootloader, an optional late Kconfig-selected component, ordinary and generated
CcInfo libraries, application headers and a configuration-owned partition CSV.
Dependencies explicitly include VFS and the UART/USB console drivers required by
the selected SDK defaults. It has no dependency on a particular application/Git
checkout. External manifest probes bind registered source catalogs and overlays; optional manual imports test catalog/interface isolation.

| Contract | Evidence and limits |
|---|---|
| Source/header inputs | Backend/analysis tests check interfaces; executed probes require one compile per affected configuration after a TU body edit, plus dependent archives/links. |
| Optional/private branches | Poison source/link options must remain unselected; public/private interfaces remain isolated. |
| Native stage boundaries | Configure, source generation, planning, individual compiler/archive, link, image, size and package have distinct actions/templates. |
| Ordinary/generated libraries | Source bridge compiles with late SDK machine settings and preserves declared generated inputs; host archive reuse is not promised. |
| Multiple images | Each owns object/archive trees and paths; identical declarations do not guarantee cross-owner sharing. |
| Defaults and metadata | Canonical resolution/model tests check semantics; projected recipes preserve unrelated object entries. Metadata reaching headers/flags can affect many units. |
| CSV binding | The native table producer binds its CSV; bootloader source-selection defaults need no CSV File. Checks/packages consume layout evidence; application settings/header changes can affect compilation. |
| Source return | Execution probe returns to original bytes and measures cache behavior. |
| Independent SDK/chip | Separate selection/isolation probes; no unselected SDK resolution or inferred worker execution. |
| Operator isolation | Operator sources/device arguments are absent from image action inputs. |

Run explicit real-SDK tests:

```sh
bazel test //tests/integration:esp_idf_smoke_test
bazel test //tests/integration:esp_idf_image_test //tests/integration:esp_idf_bindings_test
bazel test //tests/integration:esp_idf_build_test --test_timeout=7200
bazel test //tests:esp_idf_sdk_tests --local_test_jobs=1 --test_timeout=7200
```

These tests are `manual`, `local` and `requires-network`. They use the declared
hash-pinned Bazel executable selected by RULES_ESP_IDF_TEST_BAZEL_VERSION
(9.0.2 or 9.3.1; default 9.3.1) and isolated workspaces/output bases. Smoke
builds the small checked application, an imported-project checked bootloader and an extended
bootloader with extra dependencies, repeats the build for reuse, and analyzes
Factory/OTA/package targets. It does not substitute for the full application
execution-cache probe. `--test_arg=--manifest-probe` adds explicit CMake imports,
active manifest requirements, transitive textual `.c` includes and an optional
component that deliberately cannot compile/link if incorrectly selected.

`--test_arg=--repository-cache=/path/to/cache` reuses verified archive bytes while
keeping action/output state isolated. For matching SDK/tools,
`--test_arg=--reuse-archives-from=/path/to/output_base` also reuses immutable tool
extractions read-only. SDK sources, configuration, Python provisioning and action
state still initialize in the consumer. These accelerations do not establish an
empty download/extraction cache. All initialization must follow from the first
build; an immutable SDK/tool checksum mismatch must fail rather than update a pin.

The image/bindings diagnostics use aquery and report ordinary stage declarations.
Bazel 9.3.1 does not serialize these action templates or their expanded children in
aquery output. The build probe actually compiles/packages the fixture, repeats unchanged builds,
edits and restores a native source, checks a trailing comment and an unused
Kconfig value, and replays through a private disk cache into clean outputs. A
native body edit must preserve configuration, SDK indexing and both planner actions and rebuild
only the changed translation unit for each of the two application configurations.
Archive/link stages follow changed artifact bytes. A trailing source comment retains planning and published bytes; link reuse depends
on whether the selected options permit a complete native-input projection. An unused Kconfig value repeats configuration and may recompile all header consumers;
there is no compiler input/configuration filtering. Archives, conversion and image
bytes remain unchanged for this fixture when object bytes are equal. Logs must distinguish expanded
compiler actions from template declarations; no closure-only assertion substitutes
for this per-unit execution check. Detailed reports separate executed spawns from
cache-hit records; source return must reuse objects without compiler executions.
The report includes stage wall times and actual compiler executions. Opaque compiler
specs/responses retain complete native link bindings; a comment can therefore repeat
linking even when archives and final image bytes are unchanged.

The current compiler path has no GCC input-probing or classification actions.
Previous whole-SDK probe experiments do not establish timings or cache counts for
this path; fewer compiler starts alone are not a performance result.

Executed on Linux x86_64 with Bazel 9.3.1: all 59 unit/analysis targets passed,
including constant-origin coverage, Kconfig budget parity, changed SDK table
geometry and frozen ELF/archive compatibility fingerprints. The SDK-free action
template test passed both ordinary and conservative macro/forced-header cases
with nested Bazel 9.0.2, including source/configuration edits, comment/link reuse,
membership, legacy JSON and clean replay. The network test passed all twelve
productive stages with positive reachable controls. Source-archive validation and
the API documentation build passed; four real GCC launcher tests also passed.

An isolated SDK 6.1-beta1 / ESP32-C5 / CMake v2 publication build executed two
Configure, GeneratorPlan, GenerateSources and PartitionTable actions, one per
Factory/OTA configuration. Both descriptors used the selected SDK's 4 KiB table
reservation, and both native table binaries matched the existing fixture baseline.
An unchanged repetition executed no productive processes. This requests layout
evidence only: it does not compile, link or convert firmware. Other SDK table
implementations, a full firmware cache probe for the current pipeline, remote
workers/cache transport and hardware execution have not been revalidated here.
Earlier RAM/SDK matrix records below do not extend that scope.

Execution logs, profiles, hashes and complete declared input inventories remain
separate evidence. Every whole-SDK build stage uses compact logs, including source
edits that re-expand templates for otherwise cached objects. Unsimplified JSON
would repeat the complete compiler payload for every recorded object. Complete
profiles identify each local process and its source/image action, separately from
cache hits. Full compiler inventories remain in the compact logs; summary
projections do not replace them.
Completed-stage evidence is retained when a later stage fails. See
[Bazel execution log formats](https://docs.bazel.build/versions/main/remote-execution-caching-debug.html).

The optional `--test_arg=--action-cache=/explicit/path` build-probe flag reuses a
cache for implementation-upgrade experiments and records that path in the report.
Such a baseline is warm and must not be reported as a cold first build. The source
edit includes a per-invocation nonce so it deliberately requires two real compiler
executions even when an earlier probe populated the cache. Equal cache entries across output bases are
observations, not a broader source-wheel/repository sharing guarantee. The default
remains a private, initially empty disk cache. A warm probe explicitly requests
materialization of the factory/OTA model JSONs with
[`--remote_download_regex`](https://bazel.build/reference/command-line-reference#flag--remote_download_regex),
because cached intermediate artifacts need not otherwise exist locally. This is
diagnostic output retrieval, not a new image action or a cache-key change.

Clean replay requires positive disk-cache hits and byte-identical restored
image. Its unslimmed trace profile must account for every local process. Only
upstream `CopyFile`/`PyVenvRewriteBin` launcher preparation may execute; image
compile/link/image/package work must be reused. Preparation is reported
separately, without claiming that every spawn is cacheable. A local disk-cache
result is not evidence of remote-cache transport or another worker's execution.

## Configuration And Table Execution

`bazel test //tests/integration:esp_idf_configuration_test` builds the
partition-table output group for Factory, OTA and imported bootloader contexts,
then packages a declared raw storage payload with the SDK's native OTA data.
It verifies component/project Kconfig roles, package-crossing relative includes,
conditional values, equal resolved custom tables and unchanged input CSV. A fresh
standard-table configuration and its imported bootloader use no additional CMake
resources; their source provenance and CSV/binary digests must match the selected
SDK's partitions_singleapp.csv and each other. Native publication must accept
Bazel-staged input Files and preserve the OTA partition's exact size. The probe
rejects any compile/archive/link/image process. Versions and CMake lifecycles use the regular SDK test arguments, e.g.
`--test_arg=--version=6.0.2 --test_arg=--build-system=v2 --test_arg=--bootloader-build-system=v1`.
This is execution evidence for configuration, table and native publication adapters;
it exercises no firmware compilation.

## Project Metadata Execution

`bazel test //tests/integration:esp_idf_project_test` resolves a native project
with an explicit version and an ordinary imported CMake application with its own
name and `PROJECT_VER`. It changes only the imported CMake version, then restores
the original input through a private disk cache. The changed version must execute
exactly one Configure action; the native project's metadata stays unchanged.
Restoring the original CMake input must reuse Configure. The probe requests only
layout evidence and rejects compile/archive/link/image processes. Application
image/cache tests separately check the binary descriptor's project name/version
and embedded ELF digest against the actual published ELF in every build stage.

## RAM Image Execution

```sh
bazel test //tests/integration:esp_idf_ram_tests --local_test_jobs=1 --test_timeout=7200
```

The named RAM cases declare SDK 5.1.7/ESP32-C3/v1, 6.1/ESP32-C5/v1,
6.1/ESP32-C5/v2 and 6.1/ESP32-S3/v1. Each materializes an independent consumer
from `tests/fixtures/ram` and starts with an ordinary image build in an isolated
output base. Native and imported projects each build RAM and pure-RAM variants.
The probe checks resolved Kconfig and image policy, nonempty ELF/MAP/BIN, allocated
ELF sections against the native linker's memory declarations, executable entry-point
membership and the BIN header/entry point and declared initialized payload. ELF
parsing uses the reviewed pyelftools dependency. This inspection is not a complete
BIN loader or runtime-memory proof.

An unslimmed execution profile distinguishes actual compiler/archive/link/image
spawns from registered actions. A separate aquery traverses ordinary image artifact
dependencies and checks the absence of publication dependencies and preservation
of `block-network`; it does not expose expanded compiler/archive actions. An
unchanged build must execute no spawns and preserve output hashes. A defaults
change from RAM to the ordinary application build type requests only configuration
and must replace the resolved RAM policy with `app_partition`; returning to the
original defaults must restore ELF/BIN bytes. A separate flash configuration must
still publish its ordinary application image. RAM and pure-RAM image/layout
compatibility requests must fail with the explicit RAM diagnostic. A retained
2 MiB BSS object must fail at native linking before conversion. These checks do
not load or execute firmware.

The cases above are declared integration coverage. Executed results and any
SDK/backend restrictions must be recorded separately; they do not establish the
entire supported SDK/chip/worker matrix or hardware behavior.
An optional `--test_arg=--action-cache=/path/to/cache` reuses a caller-selected
action cache for adapter/debug replay. The report marks this with
`reused_action_cache`; first-build compiler/archive/link/conversion execution is
required only with the default initially empty private action cache. All artifact,
unchanged-build, placement and overflow checks still apply to replay runs.

Executed on Linux x86_64 with Bazel 9.3.1:

| SDK | Chip | CMake | Executed coverage |
| --- | --- | --- | --- |
| 5.1.7 | ESP32-C3 | v1 | Complete RAM probe, with a caller-selected action cache |
| 6.1 | ESP32-C5 | v1 | Complete RAM probe, with a caller-selected action cache |
| 6.1 | ESP32-C5 | v2 | Complete RAM probe, with a caller-selected action cache |
| 6.1 | ESP32-S3 | v1 | Complete RAM probe, with a caller-selected action cache |

The completed probes validate all four native/imported RAM/pure-RAM variants,
normal flash publication, both RAM placement rejections, RAM-to-flash policy
selection and restoration, unchanged outputs and the native linker overflow
failure. The 6.1/ESP32-C5/v1 initial image stage was also executed in an empty
output base and private action cache: four Configure actions, 2,520 compiler
actions, 258 archive actions and four link/conversion actions each produced all
four ELF/MAP/BIN sets. The 5.1.7/ESP32-C3/v1 probe executed all initial image
spawns (2,164 compiler and 154 archive actions, four link/conversion actions each)
and the flash-publication spawns without disk-cache hits, using the supplied cache.
Those counts describe this fixture, not resource budgets. The replay results do
not establish an empty-action-cache run of every stage or another
SDK/chip/backend combination. Hardware loading and runtime stack/heap sufficiency
remain untested.

## Direct Diagnostics And Evidence Levels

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
[cache reference](reference/esp-idf-cache-audit.md).

Generated reports remain outside source control. Hardware acceptance requires its
own environment, device policy and explicit authorization.

## Release Archives

Every catalog entry has a manual public-API source test. It downloads the pinned
full SDK archive and current series constraints, verifies SDK integrity and checks the SDK's
numeric version metadata without resolving Python or compiling image:

```sh
bazel test //tests/integration:esp_idf_release_archives_tests --local_test_jobs=1
```

This suite downloads large archives. Select an individual entry, such as
`//tests/integration:esp_idf_release_v5_0_test`, to validate one release. Successful
source validation is separate from native build and execution-cache evidence.

## CMake v1/v2 Compatibility Matrix

```sh
bazel test //tests/integration:esp_idf_build_systems_tests --local_test_jobs=1 --test_timeout=7200
```

The manual network suite shares the execution-cache probe across every published
minor series: initial and patch releases of 5.0–5.2 on ESP32-C3, 5.3 on ESP32-C6,
5.4/v1 and 5.5/v1 on ESP32-C6, 6.0/v2 and 6.1-beta1/v1/v2 on ESP32-C5.
These are independent test cases, not a claim that every patch/chip/host combination
has executed. Older cases explicitly select Python 3.10 and the combined `driver`
component; newer cases explicitly select Python 3.12 and split console drivers.
The 6.0/v2 case explicitly selects v1 for the SDK's original bootloader project;
its application config uses v2. Reports check both declared lifecycle selections.
The fixture's `--legacy-drivers` flag describes source inputs. The internal SDK
compatibility policy selects Python; the SDK checker validates it. All cases use
explicit SDK dependencies, including a local manifest component with conditional
requirements. Its optional private SDK dependency deliberately cannot compile or
link and must stay unselected. Both build systems must preserve that exclusion,
private interface isolation and source-edit/disk-cache replay behavior.

Image producer parsing tracks command directories within the build tree, including
relative ELF/BIN and size-check operands. Unit cases check directory changes,
Windows `/D` spelling, exact Ninja stamp bindings and rejection of directory
escapes or undeclared side commands. Native producer executables and actual File
dependencies still require supported bindings;
compile/link work stays with its owning Bazel stages. Registering an older SDK
case does not establish that its producer graph, image or cache replay has passed.
Validate each selected release and lifecycle with its own execution report.

The graph matrix accepts `--version`, `--chip`, `--build-system`, `--bootloader-build-system`, `--manifest-probe`,
`--legacy-drivers`:

```sh
PYTHONPATH=. python3 -m tests.support.image_cache --report-dir /tmp/esp-idf-v1-graph --version 5.4 --chip esp32c6 --build-system v1 --manifest-probe
```

Each SDK case must pass independently; one successful chip/release does not establish
other matrix entries. Baseline, unchanged, source edit/return and disk replay retain
separate evidence. See [ADR 0015](adr/0015-cmake-build-system-adapters.md) for
adapter boundaries, explicit dependencies and catalog semantics.

## Standalone CI And Distribution

`.github/workflows/ci.yaml` runs from the module as repository root. The ordinary
Ubuntu job checks pinned Buildifier formatting/lint, small unit/analysis suites,
repository/archive tests and generated API/release outputs. It uploads the API
and tar archive, extracts that archive into a new tree and runs the small suites
and API generation there. This checks independence from the original checkout.

The manual `workflow_dispatch` SDK job runs `//tests:esp_idf_sdk_tests`,
`//tests/integration:esp_idf_build_systems_tests` and
`//tests/integration:esp_idf_examples_test` with serialized local test jobs.
The complete SDK source archive suite is a separate explicit invocation.
A declared matrix case or workflow definition is not proof of a successful run.
Publishing a release/registry entry and flashing a device are separate tasks;
the normal workflow does neither. Consumers own their application CI/deployment.

## Isolated SDK Probe Selection

Nested SDK graph, execution and cache probes materialize the explicitly selected
rules snapshot into private regular files. They survive removal of outer
runfiles symlinks and never mutate a consumer checkout or shared SDK extraction.
Explicit SDK versions and chip sets reach the configured consumers without a
preferred-chip fallback. Optional content-addressed repository caches share only
verified downloads; output bases and mutable workspaces stay isolated. Unit
checks cover snapshot selection and survival, repository tests cover facade
recovery and controlled constraints bytes. Native build/cache results require
the separate SDK scenarios.

## Native Data And Certificate Producers

[Documentation](README.md) · [Testing](testing.md) · [Feature status](reference/esp-idf-build.md)

These probes request native producer artifacts independently of firmware
compilation. Commands run from the module root, use isolated consumers and accept
`--test_arg=--repository-cache=/path/to/downloads` for verified archive reuse.
Choose adequate private storage with `--test_tmpdir=/path/to/temporary/storage`.
The action cache is private and initially empty; no shared SDK source is edited.

## Native Data Producer Matrix

The following complete cases executed successfully on Linux x86_64 / Bazel 9.3.1 /
SDK 6.1 / ESP32-C5. Each row has an independent v1 and v2 test. The v2 fixture
actually enters `tools/cmakev2/idf.cmake`, initializes that lifecycle and declares
its image/flash/metadata targets; it is not a classic `project.cmake` application
with only a v2 label.

| Native SDK producer | v1 Bazel target | v2 Bazel target | Checked content |
|---|---|---|---|
| `spiffs_create_partition_image` | `//tests/integration:esp_idf_spiffs_test` | `//tests/integration:esp_idf_spiffs_v2_test` | Declared message bytes in SPIFFS publication |
| `fatfs_create_rawflash_image` | `//tests/integration:esp_idf_fatfs_test` | `//tests/integration:esp_idf_fatfs_v2_test` | Declared message bytes in raw FATFS publication |
| `fatfs_create_spiflash_image` | `//tests/integration:esp_idf_fatfs_wl_test` | `//tests/integration:esp_idf_fatfs_wl_v2_test` | Message bytes in wear-levelled FATFS; `PRESERVE_TIME` with explicit timestamp |
| `nvs_create_partition_image` | `//tests/integration:esp_idf_nvs_test` | `//tests/integration:esp_idf_nvs_v2_test` | Declared CSV string value in NVS publication |

Each case builds `esp_idf_config`'s `esp_idf_native_publication` output group,
checks nonempty generated bytes and the actual declared string payload, edits
only the resource/CSV, restores it, then cleans outputs and replays its private
disk cache. This is payload and producer validation, not a filesystem mount or
an exhaustive filesystem/NVS decoder.

Every baseline executed one Configure, one GeneratorPlan and two GenerateSources
actions. The isolated imported resource/CSV edit executed one Configure and one
GenerateSources action, changed the image hash and retained all firmware stages:
no compile, archive, link or conversion process ran. The imported inventory's
existing conservative Configure boundary is preserved. Unchanged, input return
and clean replay executed no productive ESP-IDF processes and restored the
original image hashes in all eight cases. Counts apply to these fixtures, not
all native producers or consumer graphs.

For example:

```sh
bazel test //tests/integration:esp_idf_nvs_test //tests/integration:esp_idf_nvs_v2_test \
  --local_test_jobs=1 --test_timeout=7200
```

### Declared FAT Timestamp Isolation

Both wear-levelling cases also completed two metadata-only phases. The fixture
declares `2000-01-01T12:34:56Z`, independently reads its FAT short directory entry's
write date/time from the generated image and compares the decoded UTC value.
It then changes only `file_timestamp` by one FAT tick, two seconds, without editing
the CMake project or payload. Under both v1 and v2 this executed exactly one
GeneratorPlan and one GenerateSources process, changed the image hash and produced
the expected new directory timestamp. Configure and all firmware stages stayed
cached. Restoring the timestamp executed no productive ESP-IDF processes and
restored the original hash; clean replay did the same. This checks actual SDK
metadata bytes and their invalidation boundary, not just argument forwarding or
hash stability under an unchanged value.

Test outputs retain `native-data.json` with SDK/chip/lifecycle/producer selection,
timestamp policy, per-phase sizes, hashes and actual process mnemonics. The
standalone [filesystem example](../examples/esp-idf/storage/filesystem_images/README.md)
has separate [release-archive consumer evidence](testing.md); it does not replace
the edit/return/lifecycle checks above. Encrypted NVS/key generation, runtime
storage access and device provisioning are outside this matrix.

## Custom SDK Certificate Bundles

`//tests/integration:esp_idf_certificate_bundle_test` and
`//tests/integration:esp_idf_certificate_bundle_v2_test` completed on Linux x86_64 /
Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1 and v2. Each enables the actual mbedTLS bundle
options, disables the default bundle and binds a declared custom public CA File.
It requests only `esp_idf_compile_plan`, so native bundle generation and its
binary-data embedding execute without compiling, archiving, linking or converting
firmware. This is native generator evidence, not a TLS connection or device trust
acceptance test.

The probe creates two temporary self-signed public CA certificates in memory;
their private keys are never written or passed into the project. It independently
parses the selected SDK's generated bundle offset/length format and compares every
DER subject and public key with those CAs. Adding the second CA changes the actual
bundle; restoring the one-CA input restores its hash. The parser is scoped to the
documented SDK 6.1 format in `gen_crt_bundle.py`, not a version-independent bundle
decoder.

Each baseline executed one Configure, SDK source index, source index,
GeneratorPlan and CompilePlan, plus two GenerateSources actions. The CA edit
executed one Configure, SDK source index, source index and GenerateSources;
CompilePlan remained cached. The original CMake resource inventory and conservative
SDK projection are preserved. Unchanged, input return and clean replay executed
no productive ESP-IDF processes and recovered the original bundle hash in both
lifecycles. Each ran all five phases with an initially empty private action cache.

The test explicitly requests only its declared generated-source tree and model
JSON with `--remote_download_regex`. This materializes those intermediate Files
for inspection when a clean replay can satisfy the top-level plan from cache.
It changes diagnostic retrieval, not action inputs, keys or productive boundaries.
The report uses the same `native-data.json` format as the data producers.

## Related Contracts

- [Native generators](reference/esp-idf-build.md)
- [Resources and certificates](reference/esp-idf-build.md)
- [Generator cache boundaries](reference/esp-idf-cache-audit.md)
- [Support qualification policy](adr/0014-standalone-maintenance-and-validation.md#feature-support-qualification)

`//tests/integration:esp_idf_signed_ota_test` declares a real SDK OTA-only app,
raw independent bootloader, signed data and package, with private key edits,
app source edits, input returns and clean disk replay. No hardware is accessed.
Unit publication cases check required signatures, mixed executable keys, stale
public evidence and final signed-data size. Execution evidence is recorded
separately from this declaration.

`//tests/unit:esp_idf_encryption_test` executed successfully with the selected
SDK esptool 5.7.0 runtime on Linux x86_64. SDK encryption/decryption restored the
original plaintext; explicitly plain regions stayed unchanged, region overflow
published no partial deployment, and mocked esptool calls selected the exact
subset before hardware. Release-mode encrypted download was rejected before
calling esptool. This validates functional SDK interoperability without hardware.
`esp_idf_flash_encryption_test` separately declares real native configuration,
publication and private signing-key/source cache edits; no device key enters it.

SDK crypto unit coverage also executed V2 ECDSA-256 signing/verification and
rejected a mismatched curve. The V1 bootloader case executed native SDK key
derivation/digest generation and checked SDK-parsed embedded image semantics;
it does not claim public verification of a symmetric digest or hardware boot.
Legacy esptool 4 command/option translation is a mocked protocol check, not an
executed older-SDK signing matrix result.

Executed native OTA-only and flash-encryption publication/cache probes on Linux
x86_64 / Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1: both complete tests passed.
The explicit shared disk cache was warm. The OTA-only first run had 443 disk
cache hits and 619 sandboxed processes; the encryption case had 33 hits and
1,030 sandboxed processes, with 74 internal actions each. These are validation
runs with the current compiler/archive implementation, not empty-cache
benchmarks. Each includes signed app and
data, an independent raw bootloader and a checked package. Private-key edits ran
exactly two Sign, two VerifySignature, two Partition and one Package action,
without Configure/compile/archive/link/conversion. A data edit ran only one Sign,
VerifySignature, Partition and Package. An app body edit compiled one unit and
updated only that app and its publication consumers. The OTA-only case reused
its archive from cache; the encryption case executed its one affected archive.
Unchanged builds, all input returns and clean
disk replay ran no productive ESP-IDF processes; replay reported 1,062/1,063 disk
cache hits and restored original public BIN hashes. The SDK directly verified
published signed BINs in every phase. Intermediate verification files are not
required to materialize when a cached package already supplies its outputs.

The encryption fixture explicitly selects NVS key protection through flash
encryption and declares an NVS-key slot; it does not select a device eFuse HMAC
key or generate host-side NVS secrets. The package remains plaintext with checked
per-offset policy. Neither test performs hardware access or establishes remote
cache transport, independent fresh-signature reproducibility, first-boot key
provisioning or acceptance on a device.

The standalone `storage/filesystem_images` example was executed from the generated
release archive on Linux x86_64 / Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1.
Its declared native-publication output produced SPIFFS, raw FATFS and wear-levelled
FATFS binaries without demanding application compilation. The unchanged build
ran only one internal Bazel action and retained all three published BIN hashes.

## Native V2 Signed-Image Regression

`//tests/integration:esp_idf_native_signing_test` completed on Linux x86_64 /
Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1 with an explicitly supplied action
cache and verified download reuse. It requested independent verified application
and bootloader BINs, not a package or a device operation. The first request
executed 918 compiler, 106 archive, two Configure/link/conversion and two
Sign/VerifySignature actions each. These are fixture observations, not a cold-cache
benchmark or universal build budget.

Private-key rotation executed exactly two Sign and two VerifySignature processes,
without Configure, public-key extraction, compile, archive, link or conversion.
An application body edit compiled one unit, updated its archive/link/conversion
and signed/verified only that application. Unchanged builds, key/source return
and clean disk replay executed no productive ESP-IDF processes and recovered both
original BIN hashes. Replay reported 1,051 disk-cache hits. This keeps the V2
private-key boundary distinct from V1's genuine embedded-public-key dependency.

<a id="native-v1-profile-rejection"></a>

## Native V1 Application And Signed Table

`//tests/integration:esp_idf_secure_boot_v1_test` passed on Linux x86_64 / Bazel
9.3.1 / SDK 6.1 / ESP32 / CMake v1. The fixture selects an explicit temporary V1
key, reflashable Secure Boot and a custom 4 MiB layout with the table at 64 KiB.
It builds and publishes the signed application, reflashable bootloader envelope,
V1 data payload and ECDSA-signed table. The SDK independently verifies published
app/data/table signatures and parses the envelope's embedded bootloader. The
symmetric envelope is not claimed to have a publicly verifiable signature.

The first phase used a shared action cache already populated by the V2 case; it
executed 831 compilers, 99 archives, two Configure/link/conversion chains, one
public-key extraction, four SecurityPlan/Sign/VerifySignature actions, one native
table publication, three placements and one package. This is an observed native
profile, not a universal cold budget or hardware result.

Key rotation executed four Sign/VerifySignature pairs, one public-key extraction,
two Configure actions, two generated-source actions, three compilers, two archives,
two links, one LinkOutputs/conversion chain, three placements and one package.
The SDK-required public File is a genuine compilation dependency. No private File
entered Configure/compile, and no unsigned table/layout publication reran.

An application-body edit executed one compiler/archive/link/conversion and one
Sign/VerifySignature/placement/package chain, without Configure or security-plan
execution. A data edit executed exactly one Sign, VerifySignature, placement and
package, with no firmware work. Unchanged, all input returns and clean replay
executed no productive ESP-IDF actions and restored the original published
hashes. Clean replay reported 980 disk-cache hits. The unit contract also checks
that disabling automatic SDK signing does not remove required table signing.
One-time qualification is separate below. Full OTA-only ECDSA application/package
execution has no matching result here. SDK-compatible chips share the same
implementation contract; these measurements do not impose per-chip testing. No
hardware acceptance is claimed.

## Native V1 Table Policy Profiles

`//tests/integration:esp_idf_v1_ota_table_test` passed on Linux x86_64 / Bazel
9.3.1 / SDK 6.1 / ESP32 / CMake v1. It requests resolved configuration and both
unsigned/deployment table output groups, without compiling firmware. Automatic
and manual OTA-only ECDSA modes produce SDK-verified signed deployment tables
with the same unsigned layout hash. The automatic phase executed one Configure,
public extraction, GeneratorPlan, GenerateSources, PartitionTable, SecurityPlan,
Sign and VerifySignature action each. Switching to manual mode executed
Configure/generator/table/security-plan work, reused the signed result from the
shared cache and still passed direct SDK verification. Its independent manual
bootloader configuration executed one Configure, with no firmware or signing
action. This is table/configuration qualification, not a full OTA-only ECDSA
application/package or device result.

Switching to unsigned policy kept the unsigned layout hash, published the raw
bytes as deployment bytes, and executed no Sign action. Changing the retained
V1 key binding in that unsigned mode executed only one public extraction and
Configure: neither signing nor signature-evidence finalization reran. The real
configuration's public resource remains a declared input; it is not pruned to
obtain this budget. Unchanged builds and key return executed zero productive
actions. The probe also exercises a signed-to-unsigned template transition:
unsigned publication uses its declared raw source, without inspecting obsolete
physical children of an expansion that now contains no signing action.

`//tests/integration:esp_idf_v1_secure_boot_table_test` also passed its focused
`--test_arg=--table-mode=manual` case on that matrix with reflashable Secure Boot
V1 enabled. Its table phase executed one Configure, public extraction,
GeneratorPlan, GenerateSources, PartitionTable, Sign and VerifySignature each;
the SecurityPlan recipe was reused from the shared cache. The SDK directly
verified the signed table. The independent manual bootloader configuration
executed only Configure. It receives the declared public verification File and
projects the exact SDK-resolved derived-key existence check into empty metadata
scratch, without deriving a hardware secret there. The unsigned layout stayed
identical and the unchanged phase executed zero productive actions. Unit cases
reject another manual verification resource or derived path, a missing local
binding, V2 substitution and an out-of-build path. This focused result qualifies
manual native metadata/table publication; the independent signed bootloader
binary and complete application/package have their separate evidence below and
above respectively.

## Independent Native V1 Bootloader

`//tests/integration:esp_idf_secure_boot_v1_bootloader_test` completed on Linux
x86_64 / Bazel 9.3.1 / SDK 6.1 / ESP32 / CMake v1 with an initially empty private
action cache and verified download reuse. It requests only the signed independent
bootloader; neither application configuration nor partition-table generation is
demanded. Its explicit 64 KiB table-offset policy reserves the native boot region.
The SDK parses the embedded firmware in the published digest envelope, and the
public evidence identifies `operation = "bootloader-digest"`. There is no claim
of public signature verification for this symmetric envelope or of device boot.

The first build executed 113 compiler, 26 archive, one Configure and one
link/conversion action, plus one public-key extraction, Sign and VerifySignature
action each. Key rotation executed one public-key extraction and Configure, then
one compiler/archive/link/conversion chain and one Sign/VerifySignature pair.
The SDK-required public verification File changes legitimately: its one affected
bootloader unit must be rebuilt. No private-key File enters Configure or compiler
inputs. This differs from V2's exact key-only downstream signing budget and must
not be described as universal key-edit compilation isolation.

Unchanged, key return and clean replay executed no productive ESP-IDF processes
and restored the original public BIN hash. Return reported 11 disk-cache hits;
clean replay reported 154. These are fixture observations, not cross-worker or
fresh-signature reproducibility claims. This independent bootloader result is
narrower than the separately qualified application/table/package case above.

## Native V2 Multi-Key Packages

`//tests/integration:esp_idf_multikey_signing_test` passed on Linux x86_64 /
Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1 with two ordered local executable
signers, one data signer and an explicit package trust set. The fixture reserves
64 KiB before the table for its fully signed bootloader; production size guards
remain active. The SDK independently verifies each executable signer and the
data signature. Unit cases reject duplicate/missing signers, incompatible trust
and a signer count exceeding the selected chip capacity.

In the warm shared cache, the first phase executed 918 compilers, four archives,
two Configure/link/conversion chains, five Sign, three VerifySignature and one
package action. Primary-key rotation executed five Sign, three VerifySignature,
one public extraction, three placements and one package. Rotating only the
second executable key executed two Sign, two VerifySignature, one public
extraction, two placements and one package; the first signed prefixes were
reused. Neither key edit executed Configure, compile, archive, link or conversion.
An application body edit compiled one unit, reused its archive, updated its
link/conversion, appended two signatures and verified only that application.
A data edit executed one Sign/VerifySignature/placement/package chain. Unchanged,
all input returns and clean replay executed no productive ESP-IDF actions and
restored baseline hashes. Replay reported 1,072 disk-cache hits. These are native
host checks, not hardware trust provisioning or remote-worker qualification.

## Shared Unsigned Image And Data Owners

The repeated native V2 multi-key qualification also requested a signing variant
through `esp_idf_image(base = ":signed_app", ...)` after selecting that original
owner's unsigned outputs. The fixture first clears that target's `signing_keys`;
its label is retained, but `base` never accepts an already signed image.
The variant's ELF demand executed zero productive
ESP-IDF actions. Its BIN/evidence demand executed exactly one SecurityPlan, two
Sign and one VerifySignature action, with no Configure, compile, archive, link or
conversion. The SDK independently verified both variant signatures. Baseline
compilation was already cached in this repeat run; its source mutation includes
a fresh fixture comment so that the one-unit compile budget is exercised even
in a warm shared cache. Input returns and replay remained empty, with 1,072 replay
disk-cache hits.

`//tests/integration:esp_idf_security_artifacts_test` passed on Linux x86_64 /
Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / v1 with two raw-data BIN demands, where the
second partition reused the first owner's typed payload. The first request
executed one SecurityPlan, one Sign and one VerifySignature. Private-key and
payload edits each executed exactly one Sign/VerifySignature pair. Unchanged,
input returns and replay executed no productive actions. No Configure, firmware,
placement or package action was demanded in any phase. This qualifies data-owner
reuse and BIN-only pruning; it does not claim that unrequested placement checks
were executed.

## Native V1 One-Time Bootstrap And Updates

`//tests/integration:esp_idf_secure_boot_v1_one_time_test` passed on Linux x86_64 /
Bazel 9.3.1 / SDK 6.1 / ESP32 / CMake v1 with the SDK's one-time profile, an
explicit temporary local key and a 4 MiB layout whose table starts at 64 KiB.
It publishes a raw native bootloader, verified V1 app/data/table and explicit
bootstrap intent. The SDK parses the raw bootloader and independently verifies
all published signatures in each phase; no host reflash envelope is substituted.

The shared-cache first phase reused baseline compilation except three genuine
public-key-consuming units and two archives. It executed two Configure/link/
conversion chains and three SecurityPlan/Sign/VerifySignature chains. Key rotation
executed one public extraction, two Configure, three compilers, two archives,
two links, one conversion, three Sign/VerifySignature/placement chains and one
package. These are the SDK's embedded-public-key dependencies, not private Files
entering configuration or compilation. A fresh application-body edit compiled
one unit, reused its archive and updated only its link/conversion/signature and
publication consumers. A data edit executed one Sign/VerifySignature/placement/
package chain. Unchanged, all input returns and clean replay executed zero
productive actions; replay reported 977 disk-cache hits and restored hashes.

A focused `--test_arg=--first-only` run also passed with the bootstrap raw
bootloader's explicit public-key binding checked against app/table trust. After
bootstrap it built an update-purpose package without a bootloader replacement:
exactly one Package action executed, with no firmware, signature or placement
action. The SDK verified the update app/table. First and unchanged builds of
`@sdk//tools:provision-v1` both executed zero productive artifact actions. The
operator has no image/package dependency; package directory and port are runtime
arguments. No operator was run against a device.

Publication units reject missing/different raw-bootloader public bindings,
bootstrap without a bootloader/app, update with a bootloader and missing SDK
Python provenance. Operator units check bootstrap confirmation before runtime/
device access, SDK/provenance mismatch, relative workspace paths, two runtime
ports, update selection, tampered Files and failed preflight without writes.
Successful mocked flashing receives the same loader object checked by preflight.
The selected SDK's virtual ESP32 eFuse model accepts fresh bootstrap and rejects
update on that fresh state; enabled/protected/occupied-field cases are modeled
without burning eFuses. These checks do not qualify physical first boot, ROM
acceptance, device-secret provisioning, serial writes or on-device OTA behavior.

Independent TEE validation is exposed by
`//tests/integration:esp_idf_tee_test` and `esp_idf_signed_tee_test`. Their declared
SDK 6.1 / ESP32-C5 / v1 cases build separate application, TEE and bootloader
images, change application/service implementations and shared service YAML, restore inputs
and perform clean disk replay. The signed case also rotates the temporary key
and directly verifies each published executable with the selected SDK.

The service fixture declares an application-facing CMake/YAML import separately
from the secure implementation import. Implementation Files shared into an
application include scope remain valid inputs of conservative compiler/linker
fallbacks. The fixture keeps those existing completeness rules and instead
selects each configuration's actual service inventory.
Its public include directory follows the original SDK example and contains no
implementation bodies. Unique body comments and interface names make
mutation inputs fresh in a warm shared cache; baseline and restored bytes stay
identical. Per-stage Bazel profiles are retained in the test outputs for diagnosis.

Large SDK and standalone-example fixtures honor `TEST_TMPDIR`; select a temporary
filesystem with room for their complete File-bound plans using
`--test_tmpdir=/path/to/temporary/storage` and run them with
`--local_test_jobs=1`. This changes test storage/scheduling, not productive input
bindings or cache policy. Private test keys remain confined to temporary consumers.

The optional real GCC launch test was executed with an explicitly selected
`/usr/bin/gcc`. Both JSON and response protocols resolved an SDK header macro
outside all include directories and produced identical object bytes. A scalar
macro naming that same file retained its original value. Unit cases also verify
exact transitive File bindings, definition/undefinition ordering and isolation
between search contexts. This host compiler check is separate from the SDK matrix.

The optional real GCC/archiver test also executed native member aliases, including
two distinct objects with the same native basename. JSON and response archive
outputs were identical. A GNU linker script using `*libmain.a:unit.c*` selected
their code into its requested section, confirming the foreign member identity
contract independently of the SDK examples. Module object paths stayed unchanged.

The standalone `security/tee/tee_basic` example passed from the generated archive
on Linux x86_64 / Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1. Its first build
executed 1,104 sandboxed processes, with one disk-cache hit and 71 internal actions;
this is an implementation-validation run, not an empty-cache benchmark. App,
TEE, bootloader and partition table were published and checked. Its unchanged
build ran only one internal action, no productive ESP-IDF processes, and retained
all four public BIN hashes.

The standalone `security/signed_artifacts` and `security/tee/tee_secure_ota`
examples passed from the generated archive using integrated image/data signing
on Linux x86_64 / Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1. The selected SDK
directly verified app/bootloader/data and app/TEE/bootloader signatures respectively.

| Archive consumer | First build | Unchanged build |
|---|---|---|
| `signed_artifacts` | 1,068 sandboxed processes, 77 internal actions | One internal action, no productive ESP-IDF processes; all five public BIN hashes retained |
| `tee_secure_ota` | Two disk-cache hits, 1,455 sandboxed processes, 92 internal actions | One internal action, no productive ESP-IDF processes; all six public BIN hashes retained |

These are shared-cache implementation-validation runs, not empty-cache benchmarks.
Published bytes include native app-OTA and TEE-OTA initialization data as applicable.
Typed TEE placement and the native reference-slot size bound were checked. No
operator, OTA deployment, physical device or hardware acceptance is established.

Run the selected native feature fixtures with
`bazel test //tests/integration:esp_idf_feature_tests --local_test_jobs=1`, choosing
adequate temporary storage as above. The four filesystem/signing/TEE standalone
publication examples are also included in `//tests/integration:esp_idf_examples_test`.
These are separate from physical-device boot, flash/eFuse provisioning and OTA
deployment. The recorded native results identify their actual SDK/chip/backend;
representative adapter checks do not define a chip support whitelist. Remote
execution and on-device TEE acceptance remain separate validation boundaries.

Both independent TEE fixtures completed successfully on Linux x86_64 / Bazel
9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1. The raw first build used 901 disk-cache
hits, 224 sandboxed processes and 82 internal actions; the signed first build
used 1,088 hits, 54 sandboxed processes and 102 internal actions. These reused
shared caches. Each implementation-body edit compiled exactly its one service
or application unit, preserved the other two executable hashes, and reached only
the owning image/publication consumers. Its native import repeated one Configure
and SDK source index, preserving the existing conservative declaration boundary.
Private-key rotation in the signed case ran exactly three Sign, three
VerifySignature, three Partition and one Package action, without
Configure/compile/archive/link/conversion.

The shared interface edit changed its SDK custom-service ID and function name,
matching implementation and public header in both configurations. Under existing
conservative native include bindings it executed 816/raw and 821/signed compiler
actions. Only two archives, two links and one conversion executed in each case;
the signed case signed/verified only the changed TEE image. The bootloader hash
stayed unchanged. Interface edits follow these broader conservative scopes; the
one-unit budget applies to implementation bodies. All unchanged builds and input
returns executed no productive processes and restored baseline hashes. Clean
replay likewise ran no productive processes, with 1,125/raw and 1,142/signed
disk-cache hits. The SDK directly verified all three signed executables after
every signed-case phase.
