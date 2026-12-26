# ESP-IDF Rules For [Bazel](https://bazel.build)

[`rules_esp_idf`](https://github.com/ravenix/rules_esp_idf) builds standalone ESP-IDF images with SDK-derived tools. MODULE
acquires SDK sources, constrained Python runtimes and execution-host toolsets.
BUILD declares chips, build configurations, CMake component imports, native
application components, embedded resources, linker fragments and publication targets.

Repository evaluation acquires SDKs, tools, Python packages and manifest source
candidates. Every productive configure/generator/compiler/archive/link/image/check/
package subprocess works from declared inputs and carries `block-network`.
CMake never initializes Git submodules or repairs incomplete source trees. Missing
inputs fail without an online fallback. Providers pass declarations and artifact
handles; CMake configuration executes as a Bazel action. One completed CMake/Ninja snapshot and indexed declared inventories
supply configuration metadata. Canonical lexical records and context-specific header
closures let planning project stable per-unit recipes and shared input bindings
without repeating SDK/import source reads or per-unit set hashing. Bazel action
templates expand these into individual GCC and archive actions with file-specific
progress, scheduling and cache entries. Link, image
conversion, size validation and flash packaging remain separate stages. Neither
Ninja nor a nested SDK/Bazel build executes image compilation. Output trees
remain owned by each image; expansion does not create public source labels.

The SDK catalog includes published 5.x/6.x selections with reviewed full-archive
hashes and upstream moving Python constraints per minor series. Each explicit Python
binding resolves its own constrained snapshot. Labels can select a
local SDK and matching constraints. Compiler/tool archives are hash-pinned.
Multiple SDKs, chips, execution hosts and Python snapshots can coexist. SDK Python
compatibility data and explicit overrides select interpreters and leave a consuming project's
ordinary Python default independent. The tested Bazel minimum is 9.0.2;
development baseline is 9.3.1; SDK/tool host capabilities are declared in
`esp_idf/private/repositories/host_platforms.bzl`. A catalog entry is not proof that
every release/chip/host combination has been built.

## Installation And First Build

```starlark
bazel_dep(name = "rules_esp_idf", version = "0.0.0")
git_override(
    module_name = "rules_esp_idf",
    branch = "main",
    remote = "ssh://git@github.com/ravenix/rules_esp_idf.git",
)
```

Development takes place on `main`; the module version is `0.0.0`. This is a
development source selection, not a registry release. The repository is private;
Git/SSH must already have access through the developer's or CI runner's credentials.
Keep credentials outside MODULE files and repository URLs. For reproducible
dependency selection, replace `branch` with a reviewed `commit` while development
continues on `main`. Examples inside this checkout use a relative
`local_path_override` to exercise these sources. Published source archives can
instead be selected with an integrity-checked `archive_override`.

To refresh the selected development source after a `main` update, use
`bazel fetch --force --repo=@rules_esp_idf`. Git acquisition is separate from SDK
archive downloads and firmware action caches. Changed rule inputs can invalidate
analysis/actions; SDK/tool provenance and per-unit cache boundaries still apply.
The module requires rules_python 2.5.0 or newer through Bazel Central Registry;
no consumer Python archive override or SDK pip declaration is needed.
SDK MODULE registration contains no chip or image configuration.

See [examples/minimal/MODULE.bazel](examples/minimal/MODULE.bazel) for source,
Python and SDK provisioning, and [its BUILD.bazel](examples/minimal/BUILD.bazel)
for application/bootloader configurations and stages. Original upstream projects are
migrated in the [independent ESP-IDF examples](examples/esp-idf/README.md). Each has
its own MODULE with SDK selection, native BUILD and migration
README. They explicitly reuse the selected SDK source repository; no second SDK
archive is downloaded and no upstream sources are copied into this distribution.
From the minimal example:

```sh
bazel build //:package
```

The first build initializes its selected SDK/runtime/tools automatically, including
with empty caches. No manual configure or repository-generation command precedes it.
Live Python resolution can need its index again after a Bazel server restart even
when artifact/action caches are populated. Network-free image subprocesses do not
promise an entirely offline Bazel command. Bazel may communicate with remote caches
and execution services; explicitly networked repository/integration tests may fetch
inside isolated nested workspaces. Enforcement requires a supporting sandbox or
worker policy: `block-network` alone cannot isolate standalone execution and permits
sandbox-local localhost. See the [network contract](docs/reference/build/network.md#network-and-process-boundaries). CMake/Ninja,
compiler and Python must be available for the selected execution host through
SDK provisioning. Explicit component dependencies include the VFS and UART/USB
console drivers selected by the configuration.

An operator with explicit hardware authorization can flash the prepared package:

```sh
bazel run @example_sdk//tools:flash \
  --@rules_esp_idf//tools:package=//:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0
```

The `//tools:port` setting is mandatory; the command accepts no program arguments. Building image never flashes hardware.
Operator device settings and driver code remain outside image action inputs.

## Public API

The [ESP-IDF feature support overview](docs/reference/esp-idf-support.md) lists
implemented integrations, unsupported workflows and qualification limits, with
executed evidence and the corresponding upstream examples.

Load `@rules_esp_idf//esp_idf:defs.bzl` or the matching individual rule entry point:

- `esp_idf_project`: native project name/version, dependency graph, imports and explicit Kconfig/CMake inputs.
- `esp_idf_config`: independent SDK/project/build-system/defaults and native layout artifacts.
- `esp_idf_import_component`: concrete CMake sources or SDK/catalog component references.
- `esp_idf_component`: C/C++/assembly units and internal Files in `srcs`, public
  `hdrs`/`includes`/`deps`, component-only `local_deps`/`local_includes`, linker
  fragments and whole-archive declarations. Logical include paths resolve external
  and generated declared Files internally.
- `esp_idf_embed`: original or generated resource Files
  consumed through component or project dependencies; SDK-bound BINARY/TEXT assembly.
- `esp_idf_dependency_group`: declaration-only dependency grouping with optional
  `kconfig_conditions`; `esp_idf_kconfig` composes typed equality, AND, OR and NOT
  over execution-time resolved Kconfig values.
- `esp_idf_import_project`: exact ESP-IDF CMake project entry with native name/version metadata.
- `esp_idf_image`: explicit chip and config label (or an existing unsigned `base` image), with optional local `signing_keys`; produces ELF, linker map and the selected BIN with separately cached actions.
- `esp_idf_signing_key`: explicit local SDK-bound key declaration for integrated image/data signing and verification; private keys remain outside compiler and package inputs.
- `esp_idf_partition`: named image/data placement check; produces a proof and forwards original Files.
- `esp_idf_package`: deterministic checked partitions, their primary table and native
  publication artifacts, including conditional blank_ota_data output.

For development, invoke the selected SDK's `@example_sdk//tools:flash` with
`--@rules_esp_idf//tools:package=//app:package` and
`--@rules_esp_idf//tools:port=/dev/ttyUSB0`. The executable label selects its SDK;
consumers declare no flash BUILD rule. See [flashing](docs/reference/build/flash.md#flash-package-and-operator-runtime).

The SDK owns its interpreter, dependency snapshots and execution-host inventory.
`execution_hosts` defaults to `["local"]`; add foreign SDK tool-host variants when
needed and register ordinary Bazel execution platforms. The module registers its
execution toolchains; rules_python owns its interpreter toolchain registration.
Each SDK command binds exactly its own capabilities and checks package provenance.
The source `:sdk` target remains independent of local executable runtimes.
MODULE provisions Python toolchains; internal compatibility data selects the SDK
version and derives its host-interpreter label from that version. Per-SDK
`python_version` and optional `python_interpreter` inputs express overrides.
Unknown local series require an explicit selection; additional interpreter versions
require a complete SDK binding and matching BUILD toolchain. Bootstrap and SDK
bindings remain independent. The original `python_3_12_host` and `python_3_10_host`
repositories serve provisioning and tests; BUILD tools use normal worker-selected
rules_python toolchains. rules_python 2.5.0 owns their standard py_binary launchers,
runfiles and import initialization; the SDK binding retains provenance and checked
snapshot inputs. Fixed development packages use a separate pip.parse hub. The
standalone MODULE selects rules_python 2.5.0 through Bazel Central Registry.

Consume the default SDK bootloader as `project = "@<sdk>//:bootloader"`. The facade
uses `esp_idf_import_project` with only the subproject's own source Files and no
application CSV. Native name/version metadata is resolved by CMake. The SDK
capability label is `@<sdk>//:sdk`; generated metadata creates no BUILD APIs.
`esp_idf/providers.bzl` exposes artifact/declaration providers. `private/` is
implementation detail even when individual files require export visibility.

Both MODULE and BUILD select an SDK with `@<sdk>//:sdk`. SDKs expose semantic
`:constraints`, `:bootloader`, `:components`, `//components:<name>` and
`//tools:flash` targets, plus optional testonly `//testing:unity` and
`//testing:unity_main` host libraries.
Original files are available exclusively from the optional `<sdk>_sources` export;
SDK metadata files and local runtimes are internal. The [complete facade reference](docs/reference/build/setup.md#module-and-build-ownership)
defines public labels and repository ownership.

`esp_idf/component_manager.bzl` provides `esp_idf_component_manager.from_manifest` for automatic
manifest-driven registry/Git/local candidate acquisition and explicit overlays.
MODULE declares possible manifest roots; BUILD alone selects chip, Kconfig and the
active source/version solution. Conditional branches can provision extra candidates.
The configure action runs the SDK solver offline against declared catalogs and
imports; no image action downloads dependencies. Public source views and manual
immutable repositories remain supported. See the
[source catalog contract](docs/reference/build/sources.md#manifest-source-catalogs).

The facade's bootloader project provides `EspIdfProjectInfo` consumed by a normal
config/image. Its original CMakeLists defines startup, settings and
artifact producers. Shared defaults may contain unused custom CSV filenames;
bootloader configuration consumes no application CSV or application Configure
output. Both single-partition OTA and multi-partition factory releases use
`esp_idf_package`; independent image builds remain available. Binary conversion and size/placement recipes come from that
project; no kind or image-role selector exists.

CMake v1/v2 use the same stage boundaries. Each build configuration explicitly
sets `build_system = "v1"` or `"v2"`; adapter availability does not infer intent.
Strong requirements select SDK work; optional catalog components do not
implicitly become linked archives. Kconfig conditions resolve during execution,
so they cannot create Bazel selects/toolchain transitions after analysis.

Portable SDK Unity cases run through native Bazel `cc_test` with the selected
SDK's optional [Unity host libraries](docs/reference/build/host-tests.md).
The core and main are separate; other C/C++ frameworks remain consumer-owned.
The [standalone host example](examples/esp-idf/system/unit_test/README.md) executes
original SDK cases without flashing, QEMU or CMock. Host sources compile
independently of ESP firmware and preserve its configuration/action cache boundary.

## Documentation And Development

Use the [consumer setup guide](docs/migration.md),
[build reference](docs/reference/esp-idf-build.md),
[cache reference](docs/reference/esp-idf-cache-audit.md) and
[testing guide](docs/testing.md). [Architecture decisions](docs/adr/README.md)
record rationale, alternatives, failure behavior and validation limits. The
[repository layout](docs/reference/repository-structure.md) and
[contributor guide](CONTRIBUTING.md) define ownership and release workflow.
[Generated API documentation](docs/BUILD.bazel) is built with `//docs:esp_idf_api`.

GitHub Actions validates `main`, pull requests and explicit SDK-test invocations.
Consumers own application CI and deployment. The
[explicit-input principle](docs/adr/0001-independent-rules-module.md#explicit-inputs-and-selection)
forbids speculative project/host discovery. Default pins are explicit declarations.

## Documentation by task

Use the [documentation task index](docs/README.md#find-the-right-contract) to find
the complete contract. The [build index](docs/reference/esp-idf-build.md),
[cache reference](docs/reference/esp-idf-cache-audit.md) and [testing guide](docs/testing.md)
explain build setup, reuse boundaries and validation scope, with links to the
corresponding detailed contracts. The [thematic ADR index](docs/adr/README.md)
explains why the boundaries exist.
