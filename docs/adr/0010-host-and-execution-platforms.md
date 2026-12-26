# ADR 0010: Bazel Platforms And SDK Host Adapters

## Status

Accepted. Repository host, action execution platform and firmware target platform
are separate contracts. Bazel owns platform matching and toolchain resolution.

## Platform Ownership

Repository acquisition and live Python resolution run on the Bazel host. Productive
CMake, generator, compiler, archive and publication actions resolve the SDK execution
toolchain at their own action owner. The BUILD-selected chip and inspected compiler
payload determine the firmware target. Configuration produced by an action cannot
change analyzed targets or choose a worker retroactively.

SDK execution_hosts declares the available tools.json host variants. The internal
extension maps these upstream keys to @platforms OS/CPU constraints and necessary
ABI/runtime constraints. It does not emulate Bazel platform selection. Consumers
register ordinary execution-platform labels; their executor and exec_properties
remain consumer infrastructure. No arbitrary ambient host override is consulted.

Worker tool selection and firmware machine selection meet at artifact actions.
The arrows separate these dependencies from the local operator's platform:
only the checked package crosses to that independently selected command.

```mermaid
flowchart TD
I["MODULE execution-host inventory"] --> E["Bazel-selected execution platform"]
  E --> A["Worker host adapter and tool binding"]
  T["SDK chip/ABI/libc configuration"] --> B["Target artifact actions"]
  A --> B
  L["Local operator platform"] --> O["SDK command after package preparation"]
  B -->|"checked package"| O
```

The adapter table contains only upstream tool-host identifiers and their OS/CPU/
system mapping. Wheel filenames, URLs and Python version inventories do not live in
that table. Bootstrap wheel selection delegates to rules_python/pip. Cross-resolution
uses a derived package-platform adapter, with explicit Python/ABI arguments. Linux
resolution and artifact selection share the explicit manylinux 2.28 ceiling and
include older compatible tags/legacy aliases. Public PyPA packaging generates macOS
compatibility tags, including universal2 and older supported wheels. The isolated
launcher supplies MACOSX_DEPLOYMENT_TARGET=11.0 explicitly to foreign macOS resolution;
the inherited variable is ignored. See the [uv platform contract](https://docs.astral.sh/uv/reference/cli/#uv-pip-compile--python-platform).
Unsupported cross-resolution formats fail instead of using a nearby architecture.

ARM32 requires an explicit linux-armel or linux-armhf ABI. The ABI values are real
Bazel constraints under esp_idf/constraints. Repository OS/CPU alone cannot identify
floating-point ABI. Unknown OS/CPU combinations fail before executing tools.

The supported Linux execution contract defaults to glibc >=2.28; musl workers must
declare the musl constraint and do not match these SDK toolchains. The macOS contract
defaults to >=11.0; older workers must declare the incompatible runtime value. These
constraint defaults state supported prerequisites, not machine probes. An omitted
value therefore does not prove compatibility: consumer worker definitions must
explicitly declare incompatible environments and the executor must satisfy the
minimum. The default preserves ordinary local-platform use; it is not automatic
libc or macOS-version discovery. Python's
actual WHEEL validation remains a runtime check. Local native package selection can
require a newer system than these minimum worker-wheel floors; such a snapshot is
not evidence of interchangeability with an older worker.

## Toolchain And Compatibility Contract

One SDK execution selection supplies compiler/CMake/Ninja and the matching Python
runtime. The runtime provider validates its SDK release and dependency host.
Construction for a worker's standard Python binary uses the import host, including
Bazel's launcher packaging tools. Its target interpreter remains selected for the
worker, and firmware action execution stays on that worker. This distinction avoids
requiring a C++ cross-compiler merely to prepare Bazel's Python launcher. Package
pins for foreign workers are constrained by the freshly resolved SDK-local base;
foreign interpreters and native extensions are not executed during provisioning.
Workers need compatible Python wheels for their SDK constraints. Native packages
require prebuilt wheels selected for the worker. The permitted esptool/future source
packages build on the import host using the SDK-locked backend; their wheels and
the host-selected backend must pass platform-independent pure Python validation
before entering the worker runtime. Host-native source results are rejected.

Complete inspected machine/ABI/libc/target-payload contracts must agree across host
variants. Physical archive identity remains distinct. The standard C++ toolchain
metadata describes inspected compiler distributions; native firmware compilation
uses declared per-unit/archive action templates because its machine settings and
active graph are produced by CMake actions. This preserves ordinary CcInfo source
bridging without pretending the late graph is analysis-time cc_library structure.

SDK execution bindings group variants by execution host and select toolsets by
BUILD chip. Extra SDKs may add metadata work and configured targets. Each action
still receives only its selected SDK runtime/toolset. Registration is a supported dependency-MODULE operation, and consumer root
registrations retain priority. rules_python registers its own interpreter hub without
additional version-specific registrations from this module. Registration does not read
runtime installations; the selected configured targets perform materialization.

## Local Operators And OS Adapters

The operator platform inherits @platforms//host:host. Only two explicit ARM32 ABI
variants are additionally declared; no ten-platform operator matrix is maintained.
The SDK-owned `//tools:flash` command binds its local runtime. Its runtime
transition clears package/port and image/machine/request settings, selects the SDK's
Python ABI and disables zip launchers. It preserves the chip setting, so cross-chip
preparation reuse is not promised. It never selects the execution worker.

OS behavior remains where actual process/filesystem semantics require it: native
path separators and executable suffixes, clean Windows system environment, Windows
CMake/Ninja quoting and GNU compiler response-file quoting. These are adapters,
not scheduling policies. Component catalog processes use the same host adapter.

## Validation Limits

Units and static checks exercise platform mappings, local platform inheritance,
ABI values, provenance and transition boundaries. Repository/analysis fixtures and
native OS CI need separate execution. No remote execution, cross-worker cache hit,
Windows launcher or hardware acceptance follows from successful syntax/unit checks.
