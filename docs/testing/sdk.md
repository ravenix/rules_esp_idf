# Native SDK, configuration and backend matrix

[Documentation](../README.md) · [Topic index](../testing.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## ESP-IDF 6.1.1 Compatibility Evidence

The catalog pins the official full 6.1.1 archive (including submodules) to the
upstream release-asset SHA-256. Exact `6.1.1`/`v6.1.1` selection and ordering keep
the patch identity while using 6.1-series constraints. Repository tests cover
these selections and the controlled moving-constraints adapter. Its fixture
replaces the catalog's actual URL derivation and asserts that substitution took
place, so the local-snapshot check cannot silently fetch live upstream bytes.

Two native firmware/cache cases are declared in the existing backend suite:

```sh
bazel test //tests/integration:esp_idf_v611_xtensa_v1_test \
  //tests/integration:esp_idf_v611_riscv_v2_test --local_test_jobs=1
```

They select SDK 6.1.1 / ESP32-S3 / CMake v1 and SDK 6.1.1 / ESP32-C6 / CMake v2
respectively, exercising the full existing firmware/cache fixture with manifest
conditions. These are representative architecture/backend checks, not a chip
support whitelist or a requirement to test every chip. The shared target contract
is defined in [ADR 0009](../adr/0009-sdk-derived-machine-toolchains.md).

The Xtensa / CMake v1 case passed on Linux x86_64 / Bazel 9.3.1 / SDK 6.1.1 /
ESP32-S3. Its shared disk cache was available, but the baseline reported no disk
hits: it executed 1,669 compilers, 191 archives, three Configure/link/conversion
chains and two packages. Actual application/bootloader artifacts, metadata and
the selected backends were checked. These are fixture measurements, not universal
action budgets or hardware acceptance.

A fresh application-body edit compiled exactly one unit per application
configuration, updating only those two archive/link/conversion/publication chains;
Configure and SDK source indexing did not run. A trailing-comment edit executed
two compilers, two source indexes and two links, with no archive or conversion
and identical published hashes. Adding an unused Kconfig symbol executed two
Configure actions and 1,545 compilers because the effective `sdkconfig.h` is a
complete input of its consumers. Archives and conversion stayed cached, and
published hashes remained equal. This retains the conservative configuration
boundary rather than asserting that an unused definition avoids compilation.
Unchanged, source/comment return and configuration return executed zero
productive actions. Clean disk replay executed zero productive actions, reported
1,913 disk-cache hits and restored all published hashes.

The RISC-V / CMake v2 case also passed on Linux x86_64 / Bazel 9.3.1 /
SDK 6.1.1 / ESP32-C6, including the independent v2 bootloader and the manifest's
active target condition. Its baseline reported no disk hits and executed 1,610
compilers, 171 archives, three Configure/link/conversion chains and two packages.
The application-body edit compiled two units and updated their two owning
archive/link/conversion/publication chains. The comment case executed two
compilers, source indexes and links without archive or conversion. The unused
Kconfig case executed two Configure actions and 1,489 compilers, preserving the
same complete-header boundary and unchanged archive/image bytes. Unchanged and
all input returns executed zero productive actions. Clean disk replay executed
zero productive actions, reported 1,834 disk hits and restored all published
hashes. These representative results validate SDK integration and cache behavior;
they do not define chip-specific support tiers or certify device behavior.

The graph probe accepts explicit SDK/chip sets:

```sh
bazel test //tests/integration:esp_idf_chips_test \
  --test_arg=--version=6.1.1 --test_arg=--chips \
  --test_arg=esp32s3 --test_arg=esp32c6
```

The targets are explicit diagnostic selections. `--chip` also selects one target;
it cannot accompany `--chips`.
Explicit SDK/target selections are forwarded instead of being replaced by the
harness's bounded default case. The graph probe uses a peripheral-independent
minimal declaration and analyzes application/bootloader packages and SDK-local
flash targets; it executes no CMake/firmware actions or operator command.
An optional `--test_arg=--repository-cache=/absolute/cache` selects a shared
content-addressed download cache while keeping the consumer/output base private.

A broad thirteen-target graph selection passed on Linux x86_64 / Bazel 9.3.1 /
SDK 6.1.1: all application/independent-bootloader packages and all thirteen
SDK-local flash selections analyzed successfully. Both architecture families and
the two preview chips are included. No firmware or flash action was executed;
preview status and native/device qualification are unchanged by this result.

## Image Fixture And Coverage

`tests/fixtures/image/` is a standalone public consumer template materialized
by `tests/support/image_fixture.py`. Its BUILD/MODULE templates become ordinary
files in an isolated workspace. It contains Factory/OTA configurations, a
bootloader, an optional late Kconfig-selected component, ordinary and generated
CcInfo libraries, application headers and a configuration-owned partition CSV.
Dependencies explicitly include VFS and the UART/USB console drivers required by
the selected SDK defaults. It has no dependency on a particular application/Git
checkout. External manifest probes bind registered source catalogs and overlays; optional manual imports test catalog/interface isolation.

The Bazel SDK-test entry materializes its declared module runfiles as regular
Files in the private fixture directory before preparing any nested consumer.
Configuration, image, RAM, cache and multi-SDK/chip/worker probes select that copy
explicitly. A nested sandbox therefore does not depend on symlinks into the outer
test's runfiles tree. The diagnostic helpers accept `--rules-root` for the same
explicit source selection; direct fixture preparation retains its caller's
selection. A unit regression removes a synthetic outer runfile and checks that
the materialized runtime entry remains readable.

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
Performance and cache claims require measurements of this executed path; fewer
compiler starts alone are not a performance result.

Executed on Linux x86_64 with Bazel 9.3.1: all 72 unit/analysis/documentation targets passed,
including constant-origin coverage, Kconfig budget parity, changed SDK table
geometry and frozen ELF/archive compatibility fingerprints. The SDK-free action
template test passed both ordinary and conservative macro/forced-header cases
with nested Bazel 9.0.2, including source/configuration edits, comment/link reuse,
membership, legacy JSON and clean replay. The network test passed all sixteen
productive stages with positive reachable controls. Source-archive validation and
the API documentation build passed; four real GCC launcher tests also passed.

### Partition-Table-Only Probe

This case requests layout publication only. The full firmware/cache probe has
separate execution evidence below; the scope of this case stays limited to its
requested artifacts.

An isolated SDK 6.1-beta1 / ESP32-C5 / CMake v2 publication build executed two
Configure, GeneratorPlan, GenerateSources and PartitionTable actions, one per
Factory/OTA configuration. Both descriptors used the selected SDK's 4 KiB table
reservation, and both native table binaries matched the existing fixture baseline.
An unchanged repetition executed no productive processes. This requests layout
evidence only: it does not compile, link or convert firmware. It establishes
no result for other SDK table implementations, firmware cache behavior, remote
workers/cache transport or hardware execution. The full firmware probe below
has its own SDK/backend selection and evidence scope.

### Full Firmware And Cache Probe

`//tests/integration:esp_idf_build_test` completed on Linux x86_64 / Bazel 9.3.1 /
SDK 6.1 / ESP32-C5 / CMake v2, with `--manifest-probe` and the default initially
empty private action cache. Verified SDK/tool downloads were reused. Factory,
OTA and independent bootloader images and both packages passed every phase:
baseline, unchanged, source body/return, source comment/return, unused Kconfig
value/return and clean-output disk replay. The report confirms active manifest
requirements and exclusion of the deliberately invalid optional SDK component.

| Phase | Executed native work and result |
|---|---|
| Baseline | 3 Configure, 3 CompilePlan, 1,626 compiler, 172 archive and 3 link/conversion actions; 2 packages. No cached spawns. |
| Unchanged | No productive ESP-IDF processes; all published bytes unchanged. |
| Application body | Exactly 2 compiler actions, one per application configuration, and their archive/link/conversion/publication consumers. No Configure, CompilePlan or SDK source indexing. |
| Body return | No productive ESP-IDF processes; 16 cached spawns and original public hashes restored. |
| Trailing comment | 2 compiler and 2 link actions; no archive/conversion execution; public hashes unchanged. Complete native linker inputs retain their conservative scope. |
| Comment return | No productive ESP-IDF processes; 6 cached spawns. |
| Unused Kconfig value | 2 Configure and 1,503 compiler actions. No SDK source indexing, archive or conversion execution; all public hashes unchanged. Declared configuration headers remain compiler inputs. |
| Kconfig return | No productive ESP-IDF processes; 1,527 cached spawns and original public hashes restored. |
| Clean-output replay | No productive ESP-IDF processes; 1,851 cached spawns and all original public hashes restored. |

These are actual execution-profile counts for this fixture and selection, not
universal action budgets, remote-cache transport evidence or wall-clock performance
claims. The productive implementation and its declared input/cache boundaries
were unchanged by the fixture isolation repair. The full SDK/chip/backend matrix
below remains declared coverage beyond the combinations independently executed.

Reproduce this selection explicitly; the generic target's fixture defaults are
not a substitute for its recorded release and lifecycle:

```sh
bazel test //tests/integration:esp_idf_build_test \
  --test_arg=--version=6.1 --test_arg=--chip=esp32c5 \
  --test_arg=--build-system=v2 --test_arg=--manifest-probe \
  --test_timeout=7200
```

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

The complete configuration probe executed successfully on Linux x86_64 / Bazel
9.3.1 / SDK 6.1 / ESP32-C5 / CMake v2 for both application and bootloader. It
verified all Kconfig-role, relative-include, standard SDK CSV, layout compatibility
and native-publication assertions, with verified download reuse. Across its two
artifact requests it executed 7 Configure, 8 GeneratorPlan, 6 GenerateSources,
4 PartitionTable and 3 LayoutCompatibility actions, plus one explicit data
Partition and Package each. No compiler, archive, linker or conversion process
ran. These counts describe the fixture requests, not a per-configuration budget
or hardware/firmware execution.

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

This complete metadata probe executed successfully on Linux x86_64 / Bazel 9.3.1 /
SDK 6.1 / ESP32-C5 / CMake v2, with a private action cache and verified download
reuse. Its imported entry uses `tools/cmakev2/idf.cmake`, `idf_project_init()` and
`idf_project_default()`; a v1 selection instead uses the classic project entry.
The initial request executed two Configure, GeneratorPlan, GenerateSources and
PartitionTable actions each. Changing only imported `PROJECT_VER` from
`cmake-version-7` to `cmake-version-8` executed one Configure, GeneratorPlan and
PartitionTable action; native name/version remained `native_metadata`/`2`.
Restoring the CMake input executed no productive ESP-IDF processes. No phase
compiled, archived, linked or converted firmware. A v1 metadata-edit case needs
its own execution evidence; the backend declarations alone do not qualify it.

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
separate evidence. See [ADR 0015](../adr/0015-cmake-build-system-adapters.md) for
adapter boundaries, explicit dependencies and catalog semantics.

## Related contracts

- [Architecture decisions](../adr/README.md)
- [Build reference](../reference/esp-idf-build.md)
- [Cache boundaries](../reference/esp-idf-cache-audit.md)
- [Validation and limitations](../testing.md)
