# ESP-IDF Build Reference

`rules_esp_idf` builds standalone ESP-IDF images with BUILD-owned CMake configuration,
explicit source/runtime provisioning and separate artifact actions and publication targets. The
[ADRs](../adr/README.md) explain decisions; the [cache reference](esp-idf-cache-audit.md)
defines invalidation units. Commands run from this module root unless a consumer
workspace is specified. The technical minimum is Bazel 9.0.2. Development uses Bazel 9.3.1; CI targets both versions, including nested Bazel builds.
Python provisioning requires rules_python 2.5.0 or newer through Bazel Central
Registry. `bazel_dep(name = "rules_python", version = "2.5.0")` selects the
reviewed registry release, including its MODULE version patch. SDK-owned Python
resolution remains separate from this module dependency. See the
[minimal MODULE](../../examples/minimal/MODULE.bazel) for consumer setup.

## Build Entry And Prerequisites

Bazel 9.0.2 is the supported minimum. Its repository-contents cache keys include
host OS and CPU, and it contains the interpreter-symlink relocation fix from
9.0.1. These corrections preserve reuse across output bases and host isolation
without disabling repository caching. The action-template API exists in 9.0.0.
The compatibility regression builds with a fresh contents cache, removes the
original output base and builds in a second output base using that cache.
See the [9.0.1](https://github.com/bazelbuild/bazel/releases/tag/9.0.1) and
[9.0.2 release notes](https://github.com/bazelbuild/bazel/releases/tag/9.0.2).

On a supported host with Bazel, checked-out source/configuration, SDK system
prerequisites and access to declared dependency sources, build the consumer target:

```sh
bazel build //:image
```

This is also the first command with empty output/repository/action caches. Source
acquisition, SDK tools, reviewed resolver/inspection tooling, constrained Python
packages, generated libraries, CMake configuration and artifact actions are normal
dependencies. The ELF inspector's parser wheel belongs only to repository evaluation;
CMake source templates belong to declared BUILD runtime data. Neither requires a
consumer-maintained pip declaration or a separate setup command.
There is no required fetch/query/bootstrap/lock-generation/environment activation.
Inspection and refresh commands are optional maintenance tools.

Network access is needed for unavailable declared artifacts and live Python resolution
in repository evaluation. Credentials follow the acquisition tool's supported
configuration and stay out of committed examples/index URLs. Integrity mismatches
and unavailable selections fail instead of using unchecked sources or an older
resolved package set. Supported host/system libraries and Windows symlink
prerequisites remain explicit. Repository evaluation is demand-driven; the ownership
boundary does not promise a global temporal barrier within a Bazel command.

## Network And Process Boundaries

Every productive `EspIdfConfigure`, `EspIdfGeneratorPlan`, `EspIdfGenerateSources`, `EspIdfCompilePlan`,
expanded `EspIdfCompile`/`EspIdfArchive`, `EspIdfLink`, `EspIdfImage`,
`EspIdfPartitionTable`, `EspIdfOtaData`,
`EspIdfPartition` and `EspIdfPackage` subprocess consumes declared local
inputs. `block-network` is registered on ordinary actions and all three directory-action
templates. Their children have the same sandbox boundary. There is no per-image
online option, package installation, Git update or missing-source download fallback.
The public rules/providers, JSON/response protocols, mnemonics and output paths do
not select different network policies.

CMake and preliminary Kconfig receive `IDF_COMPONENT_MANAGER=0`,
`IDF_COMPONENT_CHECK_NEW_VERSION=0` and `IDF_SKIP_CHECK_SUBMODULES=1`.
CMake applies these after tool exports; manifest parameters cannot override them.
Both generated harnesses and explicit imported projects consume complete source
inventories. An imported `FetchContent`, `file(DOWNLOAD)` or child downloader is
not a supported way to supply missing dependencies. Provision those sources first
and adapt the import. SDK v1/v2 submodule auto-initialization is disabled; incomplete
SDKs fail instead of modifying shared extractions or a consumer checkout.

| Operation | Owner and network behavior | Reuse and mitigation |
|---|---|---|
| Bzlmod dependencies and SDK archives | Repository evaluation; access when unavailable locally | Reviewed hashes, mirrors and Bazel downloads/contents caches |
| SDK constraints | Local live repository; mutable upstream URL or explicit file | Current bytes feed resolution; observed provenance is recorded; failures are fatal |
| Compiler/CMake/Ninja | Hash-bound physical repositories | Keep selection, image policy and compatibility outside extraction load closures |
| Python interpreter/bootstrap | Public rules_python repositories | Reviewed artifacts and explicit interpreter/host selection |
| SDK Python resolution | Local live repository; index refresh on first selected access after server restart | Equal canonical locks preserve snapshots; failure never falls back to old pins |
| Python wheels and permitted source builds | SDK-owned artifact/install repositories; public rules_python bootstrap | Locked backends, hashes and isolated provisioning; no firmware action installs packages |
| Component registry metadata and Git refs | Configuration-independent extension discovery | Observed catalog and explicit refresh; independent from Python freshness |
| Component archives | Extension staging then immutable physical repository | Upstream tree hash and full archive SHA-256 are distinct; first discovery may need network before archive hash is known |
| Git components/submodules | Repository staging and commit-pinned physical materialization | Staging can repeat acquisition; immutable archives/mirrors are an explicit alternative |
| Active component solving | BUILD configure, closed declared catalog | Missing/conflicting candidates fail without registry/cache fallback |
| CMake and SDK generators | BUILD actions, including imported code and child processes | No required external network; complete declared sources and sandbox enforcement |
| Compile/archive/link/image/check/package | BUILD actions | Individually cached work and complete selected tools/runtime |
| Repository/integration test harnesses | Explicit `requires-network` test actions | Nested Bazel can fetch; inner image processes retain the productive policy |
| Remote cache/execution transport | Bazel client and execution service | Infrastructure networking remains available outside the tool sandbox |
| Flashing | Explicit operator invocation after package build | Device/runtime isolation; building a package never accesses hardware |

`block-network` prevents external access only with a supporting sandbox; localhost
within that sandbox is allowed. Standalone execution and unsupported sandbox backends
do not provide enforced isolation. Remote execution operators must supply and validate
the corresponding worker policy. The semantic no-acquisition contract applies to all
supported execution hosts; an enforced-isolation claim requires execution evidence
for that particular platform. Do not use `local`, `no-remote` or `no-cache` to implement
this policy. Consumer/CI action dependencies outside these rules own their own policy.

A populated action/download cache does not disable live Python refresh. `--nofetch`
and vendoring are outside that freshness guarantee. `--repository_disable_download`
is not a network firewall: repository `ctx.execute` programs can still access the
network. A fully offline restarted Bazel command is not promised by this API.
See [testing](../testing.md#network-isolation-and-controls) for executed controls
and [cache identity](esp-idf-cache-audit.md) for invalidation boundaries.

## MODULE And BUILD Ownership

MODULE owns explicit SDK sources, immutable source pins, Python snapshots and
executable capabilities. BUILD owns chip, CMake lifecycle, components/imports,
defaults, Kconfig, partition CSV and project metadata. SDK selection has no global
active instance or replaceable module default:

```starlark
idf = use_extension("@rules_esp_idf//esp_idf:extensions.bzl", "esp_idf")
idf.sdk(name = "image_sdk", version = "6.1-beta1")
idf.sdk(name = "other_sdk", version = "5.5")
use_repo(idf, "image_sdk", "other_sdk")
```

`idf.sdk` requires `name` and accepts `version`, `source`, `constraints`,
`execution_hosts`, `package_index`, `python_version` and `python_interpreter`. Select either
an exact catalog `version`, or paired existing SDK-root `source` Kconfig and
`constraints` labels. Conflicts, duplicate/generated repository names and absent
selections fail. The module's own SDK/Python examples are development dependencies
and do not supply implicit consumer selections.

The complete supported SDK facade is:

| Label in `@image_sdk` | Contract |
| --- | --- |
| `//:sdk` | Typed source/identity provider for BUILD and direct SDK anchor for MODULE |
| `//:constraints` | Matching constraints File, available to BUILD consumers |
| `//:bootloader` | Action-free import of this SDK's default bootloader subproject, without application CSV inputs |
| `//:components` | Contextual aggregate of SDK component declarations |
| `//components:<name>` | One SDK component declaration, such as `freertos` |
| `//tools:flash` | Local flash executable bound to this SDK |

SDK selection always uses `sdk = "@image_sdk//:sdk"`. Repository/extension
contexts cannot evaluate BUILD providers. The internal metadata adapter derives a
fixed private file label in the anchor's canonical repository, validates its
schema and SDK identity, and reads static release/source metadata and lazy runtime
labels. `use_repo` aliases work through normal repository mapping. MODULE requires
the direct SDK repository anchor; arbitrary BUILD aliases cannot be followed at
that phase. BUILD rules consume typed providers and support ordinary target aliases.
Users do not select SDKs by JSON filenames.

One private SDK descriptor combines identity, release provenance, source anchors,
constraints and lazy runtime pointers. It contains no resolved lock, installed
runtime inventory or moving constraints contents/digest. The physical source
repository keeps its own extraction metadata; that implementation closure does
not load the facade adapter or command rules. Source facade evaluation reads no
Python installation, constraints bytes or locks and executes no CMake.

The SDK extension also exports the already provisioned `<sdk_name>_sources`
repository. Explicitly import it for original files or complete sources:

```starlark
use_repo(idf, "image_sdk", application_sources = "image_sdk_sources")
```

| Label in `@application_sources` | Contract |
| --- | --- |
| `//:sources` | Complete original SDK source inventory |
| `//:Kconfig` | Original SDK root anchor |
| `//:components/<path>` | Original SDK component file |
| `//:tools/<path>` | Original SDK tool/configuration file |
| `//:examples/<path>` | Original example source, defaults or resource |
| `//:<other-original-path>` | Any other explicitly inventoried original file |

This is the same physical extraction, with no extra archive, view or runtime.
The SDK facade has no original-file aliases or redundant `:sources` aggregate.
Source paths containing `components` or `tools` remain in the sources repository's
root package; semantic SDK `components` and `tools` are real separate packages.

The public rules repository facade is:

| Entry point | Contract |
| --- | --- |
| `//esp_idf:extensions.bzl`, `esp_idf` | `sdk` acquisition and SDK-specific Python selection |
| `//esp_idf:component_manager.bzl`, `esp_idf_component_manager` | `from_manifest` candidate acquisition, explicitly associated with `sdk = "@image_sdk//:sdk"` |
| `//esp_idf:tools.bzl`, `esp_idf_tools` / `esp_idf_declare_toolset` | Advanced toolset selection/inspection for a direct SDK anchor |
| `//esp_idf:python_tools.bzl`, `esp_idf_python_tools` | Optional bootstrap mirror/interpreter configuration |
| `//esp_idf:defs.bzl` and individual rule files | Native declarations, configuration, imports, embed, images, partitions and packages |
| `//esp_idf:kconfig.bzl` | Typed Kconfig condition constructors |
| `//esp_idf:providers.bzl` | The twelve public declaration/artifact providers listed below |
| `//esp_idf:repositories.bzl` | Mechanical `esp_idf_source_repository` source views |
| `//tools:package` | Command package label flag |
| `//tools:port` | Command serial-port string flag |
| `//:chip` | Advanced explicit chip setting used by image transitions |
| `//esp_idf/toolchains:execution_type` | SDK execution toolchain type for platform resolution |
| `//esp_idf/constraints:{esp_chip,esp_toolset,host_arm_abi,host_libc,macos_runtime}` | ESP-specific constraint settings |
| `//esp_idf/constraints:{linux-armel,linux-armhf,glibc_2_28,musl,macos_11,macos_older}` | ABI/runtime constraint values; OS/CPU use `@platforms` |

The public `tools.bzl` extension retains its identity and provides advanced
selection requests. It is independent of the SDK `//tools` command package.
Normal image consumers need neither that extension nor bootstrap customization.
Internal configuration settings, test targets, distribution filegroups and exported
implementation files do not extend the supported consumer API.

SDK acquisition and manifest acquisition remain separate extensions. They have
different freshness and ownership: pinned source declarations versus observed
registry/Git candidates interpreted using the selected SDK's component manager.
The explicit SDK anchor supplies SDK version, builtins and matching runtime without
duplicating version selection. The component extension consumes already declared
SDK repositories; it never reads its own extension's generated repository. Each
manifest root has its own public catalog repository, although one extension
resolution can visit several registered roots. No per-root resolver isolation is
promised. This separation permits source-only SDK use and independent manual
component provisioning without a global SDK name registry.

The SDK owns its Python snapshots and executable inventory. Its default
`execution_hosts = ["local"]` provisions the local capability; foreign hosts can be
listed explicitly. Bazel chooses the actual execution platform through its normal
registered platforms and constraints. A consumer using standard OS/CPU constraint
labels declares `platforms` directly in its MODULE:

```starlark
bazel_dep(name = "platforms", version = "1.1.0")
idf.sdk(name = "worker_sdk", version = "6.1",
        execution_hosts = ["local", "linux-arm64"])
use_repo(idf, "worker_sdk")
register_execution_platforms("//platforms:linux_arm64_worker")
```

The consumer's worker platform declares actual execution prerequisites explicitly:

```starlark
platform(
    name = "linux_arm64_worker",
    constraint_values = [
        "@platforms//os:linux",
        "@platforms//cpu:aarch64",
        "@rules_esp_idf//esp_idf/constraints:glibc_2_28",
    ],
)
```

The libc value asserts a compatible minimum; it does not inspect the worker.
Default runtime constraints preserve ordinary local-platform use, but omission is
not proof of remote-worker compatibility. musl and older macOS environments must
declare their incompatible values and cannot match these SDK toolchains.

The module automatically registers its SDK toolchains. Consumers declare no execution
extension, runtime or Python setup. `execution_hosts = []` keeps a declaration for
source-only use. Source facade queries do not initialize SDK Python. Toolchain
registration emits runtime labels without reading installations; selected host
registries can analyze several SDK capabilities. Additional SDKs do not add their
runtime Files to an existing selected action. See the [minimal example](../../examples/minimal/MODULE.bazel).

## Independent Upstream Example Sources

Each [migration project](../../examples/esp-idf/README.md) has an independent
MODULE, BUILD, README, Bazel version/settings and SDK declarations. From
its directory, `bazel build //:package` initializes its selected dependencies and
builds without a parent workspace, sibling or preparatory command. A development
local override selects the rules checkout; an explicit reviewed archive override
supports copied projects before registry publication.

Each example imports the public `<sdk_name>_sources` repository from its SDK
extension, under the apparent alias `esp_idf_example_sources`. That repository
is already provisioned for SDK 6.1: there is no second commit archive or extraction.
The selected SDK release/archive integrity identifies the original source bytes.
BUILD graphs stay local; no application CMake import or acquisition-time CMake is
used. Original sources, resources and defaults remain external to the rules release.

Each project explicitly selects source, Kconfig, defaults, resource and CSV labels.
Native declarations/resource-only graph edits are projected independently of
Configure. The original files also belong to the SDK's conservative full inventory:
editing a mutable SDK can rerun Configure, unlike editing a separately declared
application source body. Shared connection components are declared natively inside
each consumer; original local manifest paths become explicit dependency edges and
external manifest requirements retain their catalog semantics. SDK-relative
Kconfig includes resolve within the selected declared SDK without copied adapters.
An independent hash-pinned `http_archive` remains an option for unrelated projects.

## SDK Source Files And Native Inputs

SDK source repositories generate sorted explicit file exports and a complete
`sources` filegroup. Labels such as `@esp_idf_sources//:tools/tools.json` are
available after importing the selected SDK's sources repository.
There is no maintained SDK BUILD template or CMake-derived source grouping during
source materialization. Local wrappers validate source structure/version and keep
writes out of the SDK checkout; tools/cmake uses an isolated wrapper directory.

The configure model describes compile groups/public contexts, Kconfig sources/renames,
archive membership, linker/generator recipes and compiler specs. CMake include scopes
and implicit source-directory scopes may contain textual .c/.inc files or arbitrary
suffixes. Literal relative includes and actual generated producers remain significant;
macro-computed includes cannot invent undeclared roots. Absent include directories
are empty scopes. Unknown generated inputs fail explicitly.

Configuration and planning consume conservative complete SDK/import inventories
and selected tool/runtime trees. Configure shares one completed CMake File API/Ninja
snapshot. A sorted declared-file inventory supplies CMake scope membership; only
TreeArtifact children need runtime enumeration. Configuration-owned canonical lexical
records pass SDK/import textual dependencies to planning. Native bodies remain absent
from configure. Context-specific closures and immutable input sets share planning
work across units; each set is sorted, hashed and emitted once. Action templates bind
the resulting Files to individual compiler recipes. Internal indexes do not enter
compiler inputs and never substitute for the actual source/header Files.
Include scopes retain arbitrary suffixes and literal textual edges, including .c;
macro includes keep conservative applicable scopes. A depfile alone does not prune
those declared candidates. Native sources/headers retain ordinary generated File
producers. Source bodies and copts stay outside configure's graph projection when
not otherwise configuration inputs, but do participate in planning/compilation.

<a id="external-component-archives"></a>

## Manifest Source Catalogs

MODULE registers explicit manifest roots through `esp_idf_component_manager.from_manifest` in
`esp_idf/component_manager.bzl`. It provisions a configuration-independent candidate graph;
chip, build system, defaults, Kconfig and partitions remain exclusively in BUILD.
The extension runs the selected SDK's manifest/source adapters with its validated
Python snapshot. It never runs CMake or project Kconfig.

```starlark
components = use_extension("@rules_esp_idf//esp_idf:component_manager.bzl", "esp_idf_component_manager")
components.from_manifest(
    name = "managed_components",
    manifest = "//app:idf_component.yml",
    sdk = "@image_sdk//:sdk",
    provided_dependencies = {"vendor/driver": "//app/overlays/driver:idf_component.yml"},
)
use_repo(components, "managed_components")
```

| Attribute | Contract |
|---|---|
| name | Generated source catalog repository name. |
| manifest | Exactly one original YAML label per public repository; the technical root identity derives from this label. |
| provided_dependencies | Source-resolved identities, with optional namespace, mapped to original manifest anchors. |
| download_dependencies | True by default; permits acquisition of missing external candidates. |
| sdk | Direct SDK anchor selecting its matching local Component Manager runtime. |
| dependency_environment | Explicit non-secret source parameters; reserved runtime/chip settings are rejected. |
| refresh | Explicit discriminator for refreshing mutable registry/Git metadata. |

`@managed_components//:catalog` supplies `EspIdfComponentCatalogInfo`, not compiled
libraries. Registry candidates retain every possibly needed version in the observed
metadata snapshot, including solver-backtracking alternatives. Conditional ranges
are alternatives, never simultaneous constraints. Transitive candidate discovery is
bounded with an explicit failure rather than a silently truncated graph. Broad
ranges can download and stage substantially more sources than one image needs.
Acquisition can require access to sources in a branch later disabled by Kconfig.
No per-image minimal-download guarantee is possible before BUILD selection.

Overlays substitute acquisition sources before registry/Git access for their full
identity. Their versions still must satisfy active requirements. A broken or
incompatible overlay never falls back to a downloaded source. Root manifest overrides
are interpreted by the upstream solver before overlay substitution. Transitive
sources use the same policy. Unreachable overlays remain unmaterialized; a source
reachable only through a possible conditional edge can be materialized early.
`download_dependencies = False` performs no registry/Git acquisition. An unavailable
candidate matters only when its edge becomes active during offline solving.

Only declared roots and manifest dependency paths introduce sources. Local paths
must stay within explicitly anchored repositories; nested/sibling YAML is not an
implicit root. Source views expose complete inventories across foreign BUILD
boundaries without modifying the original files. Registry component-tree hashes
are checked separately from full archive-byte SHA-256 hashes. Git refs become fixed
commits with explicit subdirectory/submodule provenance. Equal physical archive
specifications are shared independently of SDK/image configuration.

The catalog records one metadata snapshot. Bzlmod reuse and the explicit `refresh`
discriminator control refresh; this is separate from live Python-index resolution.
A fresh catalog with open ranges can observe newer published candidates. Exact
manifest versions narrow that variability. Generated catalogs, locks and reports
are Bazel state, not checked-in prerequisites. Extension evaluation can visit several
registered catalogs together; lazy repository materialization does not prove lazy
registry requests for every sibling registration.
The catalog rejects overrides of `IDF_COMPONENT_MANAGER`,
`IDF_COMPONENT_CHECK_NEW_VERSION` and `IDF_SKIP_CHECK_SUBMODULES`. Its explicit
non-secret manifest environment enters offline
configuration. Conflicting values from combined catalogs fail before interpretation.

Each named component repository has this complete supported facade:

| Label in `@managed_components` | Contract |
| --- | --- |
| `//:components` | Contextual aggregate for its registered root manifest |
| `//:catalog` | Typed source catalog for explicit component declarations |
| `//components:<identity>` | One complete component identity, such as `espressif/mdns` or `local_component` |

`components` is one Bazel package. Namespace and component form the target name;
namespace names do not create nested Bazel packages. Slash-containing names are
intentional identity preservation, so examples always retain the explicit colon.

BUILD consumes `@managed_components//:components` or an identity-specific label
such as `@managed_components//components:espressif/mdns`. Each reference retains
the original root manifest context and repository catalog. Labels denote identities,
not chosen versions. The SDK solver selects versions offline during Configure.
The aggregate preserves active public/private root requirements and require: no;
an explicit unavailable identity fails rather than disappearing.
The catalog provider directly carries typed root manifest Files and source
provenance. There is no separate manifest BUILD declaration.
Native component declarations bind the root manifest to their BUILD-owned component
name. Acquisition uses a technical root name and never infers a native name from
the repository alias or directory. Conflicting native owners fail.
Each repository has one root, while a BUILD configuration merges all active root
catalogs and solves their constraints together offline. Equal candidates deduplicate;
conflicting metadata, environments or overlays fail. Physical archives remain shared
across root facades. Splitting roots must not create independently inconsistent
version solutions.

The active graph determines solver roots. The SDK solver evaluates conditions,
target support, overrides and public/private requirements against declared Files,
SDK builtins and imports. Missing candidates/version conflicts fail without network
fallback. `require: no` supplies available sources without native compile/link edges.
Generated manifests cannot authorize unknown acquisition after analysis.

Manual immutable repositories and `esp_idf_import_component(cmake_lists=..., srcs=...,
component_name=..., identity=...)` declare an exact CMake anchor and complete
inventories without a parent search. A concrete import defaults its identity to its
declared component name; an explicit identity can bind it to a manifest dependency.
Full resolved identities remain separate from native CMake names and source/version
provenance. Registry shorthand uses the selected Component Manager's default
namespace; arbitrary explicit namespaces are preserved, while Git/local identities
may remain unqualified. Managed native names use the upstream build_name convention
(e.g. espressif/mdns -> espressif__mdns); concrete imports retain their explicit
component_name. SDK builtin fallback is a distinct binding to the actual SDK name.
Different identities cannot silently overwrite one native name. Single imports,
manifest scopes and aggregates use the same resolved identity-to-native mapping;
missing bindings fail. Public labels are //components:<resolved-identity>, including
//components:vendor/component and //components:local_component. The aggregate
:components retains active public/private requirements and require: no semantics.
BUILD-only imports cannot suppress earlier acquisition; use MODULE overlays when
that is required. Conflicting active manual/managed roots fail.

## SDK And Build Configuration

`esp_idf_project` describes a native BUILD-owned project. It requires
`project_name` and `project_version` and declares `deps`, available `imports`,
`cmake_inputs`, `kconfigs`, `project_kconfigs`, `kconfig_inputs` and optional
`project_scope`. Concrete imports may be selected through `deps`; available imports
alone select no root. Its BUILD package defines the logical project directory.

`esp_idf_import_project` describes an existing CMake project with an exact
`cmake_lists` File, complete `srcs` and optional `cmake_target` for projects with
several executables. It accepts the same dependency, resource and Kconfig inputs.
Its actual name and version come from CMake; BUILD supplies no metadata override.
Both rules provide `EspIdfProjectInfo` without running actions. Native name/version
strings are known during analysis; imported values are resolved during Configure
and stored in the existing model File carried by `EspIdfConfigInfo`. Generated
strings never determine labels, transitions, toolchains or output paths. Equal
Files deduplicate; conflicting Kconfig roles or logical resource paths fail.

Each SDK facade publishes `@<sdk>//:bootloader` through the same import rule. Its
original CMake entry and own `srcs` are Files under
`components/bootloader/subproject/`, selected from the existing source inventory.
SDK components and shared CMake infrastructure come from the selected SDK. The
facade adds no CMake execution or executable/Python resolution. Its project is
chip-independent and source-only; each SDK has its own binding. The complete SDK
remains a conservative Configure input, so narrower project `srcs` alone do not
promise finer invalidation for other SDK edits.

```starlark
esp_idf_project(
    name = "application_project",
    project_name = "example",
    project_version = "1",
    deps = [":application"],
    cmake_inputs = ["partitions.csv"],
)
esp_idf_config(
    name = "factory",
    project = ":application_project",
    sdk = "@image_sdk//:sdk",
    build_system = "v2",
    defaults = ["sdkconfig.common", "sdkconfig.application", "sdkconfig.factory"],
)
esp_idf_config(
    name = "ota",
    project = ":application_project",
    sdk = "@image_sdk//:sdk",
    build_system = "v2",
    defaults = ["sdkconfig.common", "sdkconfig.application", "sdkconfig.ota"],
)
esp_idf_config(
    name = "bootloader",
    project = "@image_sdk//:bootloader",
    sdk = "@image_sdk//:sdk",
    build_system = "v2",
    defaults = ["sdkconfig.common"],
)
```

`esp_idf_config` requires `project`, `sdk` and `build_system` (`v1` or `v2`).
`defaults` is an ordered list of regular Files; directory artifacts and config
targets are rejected. Project versions belong to projects. Imported metadata is
read from actual CMake/ESP-IDF properties; missing or invalid values fail. Declared
version files, project CMake and SDK fallback semantics determine imported versions.
Configure disables Git package discovery; ambient Git state is not an input.

Configs resolve independently from their own defaults and explicit Kconfig inputs.
Shared source defaults express common hardware, flash and boot policy once;
application-only settings can use an application overlay. Common defaults may
include custom-table selection and filename values: the SDK bootloader's non-OS
build skips CSV resolution and table generation. A filename value is not a File
binding. Only the application table producer requires its CSV in `cmake_inputs`.
Bootloader offsets, table offset and supported security constraints remain relevant
and must agree with the selected flash layout at checked placement.

Each imported project's SDKCONFIG, header, CMake and JSON files are prepared from
its own inputs before CMake. Projects suppressing native Kconfig generation consume
those files normally. Their actual final outputs are published with a model-digest
check, without resolving another Kconfig scope afterwards.

The incoming image transition supplies chip before project/config/component
analysis. One config has an instance per chip and remaining Bazel settings; images
referencing that instance share Configure and native layout actions. Direct config
requests require `--@rules_esp_idf//:chip=<chip>`. Factory, OTA and bootloader configs
have no config-to-config dependencies and can execute independently.

Native metadata tokens and app descriptors use actual values, native escaping and
31-character descriptor truncation. CMake may expose name/version through headers
or flags beyond app_desc. Image ELF/MAP/BIN basenames derive statically from image
targets. Packages name their published files from checked partition labels.

Analysis collects File handles and declarations. Configure performs preliminary
Kconfig, closed-catalog manifest solving and CMake, publishing an opaque model and
support tree. Native source bodies, resource-only edges and linker-fragment
contents remain outside the native Configure projection. Version variants can use
separate project targets sharing components; configuration inheritance is absent.
Changing a shared defaults File repeats every consuming Configure action even if
only an unused value changed. CSV bytes are not bootloader Configure inputs.
Downstream reuse depends on actual projected recipes and configuration children;
version changes can affect more than the app descriptor.

## CMake Project Imports

A direct import supplies the same project provider as a native declaration. Its
`cmake_lists`, complete `srcs`, optional `cmake_target`, deps/imports and explicit
Kconfig/CMake resources describe all inputs. Additional components belong directly
to that import. The SDK facade provides the default bootloader as `@<sdk>//:bootloader` through
the same rule, with no application CSV resource.
CMake may not acquire sources, repair submodules or install packages.

## Target Selection And Machine Semantics

The SDK must contain the chip toolchain and SoC directory. Its prefix/manifest target
support distinguishes the main compiler from ULP tools and handles multiple executable
prefixes in a distribution. RISC-V/Xtensa formats are supported without a chip whitelist;
unknown or ambiguous formats fail. CONFIG_IDF_TARGET must agree with the requested
chip. Additional SDK/chip declarations do not configure unused image variants.

The chip setting selects tools before execution; CMake produces actual ISA/ABI,
C dialect and libc settings in the opaque model. The backend applies those settings
to native/ordinary source compilation. It cannot generate later Bazel transitions.
Cross-host SDK compilers must match the complete inspected target contract. Actual
host distributions and all sysroot/tool Files remain action inputs.

Complete physical archive identity is full SHA-256 plus host/role/layout. Inspection,
semantic compatibility constraints and SDK facades reference those physical tools
without mirroring them. Matching machine contracts do not promise shared ordinary
objects or models across distinct image labels. See
[ADR 0009](../adr/0009-sdk-derived-machine-toolchains.md).

## Host Platforms

Host selection is explicit. `host = "local"` normalizes the operating system and
architecture running Bazel.
It is independent of `chip`, which selects the ESP image target.

| Host family | Canonical ESP-IDF identifiers |
|-------------|------------------------------|
| Linux | `linux-amd64`, `linux-i686`, `linux-arm64`, `linux-armel`, `linux-armhf` |
| macOS | `macos` (Intel), `macos-arm64` |
| Windows | `win32`, `win64`, `win-arm64` |

The resolver understands these identifiers; a particular SDK/version must supply
all three selected roles (compiler, CMake and Ninja), or selection fails. The SDK's platform overrides select layouts such as
`CMake.app/Contents/bin`. Executable discovery and compiler tool paths preserve
Windows `.exe` suffixes. Windows ARM64 follows ESP-IDF's explicit win64 fallback when a native archive is
absent, requiring OS support for x64 execution. The per-tool `download_host` records
that selection; other architecture fallbacks are not inferred.

Execution bindings and explicit toolset declarations select `host = "local"` or a canonical host identifier.
SDK toolsets derive from that declaration and the BUILD chip. A foreign archive
declaration does not authorize running it locally; action toolchains must select
a matching execution host/runtime.

Linux ARM32 requires explicit `linux-armel` or `linux-armhf` because Bazel OS data
does not describe the floating-point ABI. Select that host on execution bindings, explicit toolsets and Python
resolve tags. Configure the dependency-owned bootstrap through the public extension:

```starlark
python_tools = use_extension("@rules_esp_idf//esp_idf:python_tools.bzl", "esp_idf_python_tools")
python_tools.configure(host = "linux-armhf")
```

The module declares a local bootstrap policy; root configure tags can replace it.
`RULES_ESP_IDF_HOST` is ignored. Register an execution platform with Linux, ARMv7
and the matching module-owned ABI constraint. SDKs without a compatible ARM32 tool
archive cannot use that host through the automatic SDK binding. ARM soft-float also needs an explicit
compatible resolver through `esp_idf_python.resolve(resolver=...)`; rules_python
must provide a compatible interpreter. No host-Python or ambient-SDK search occurs.

uv provisioning uses reviewed, hash-pinned wheels through rules_python. Its native
uv extension accepts root/rules_python configuration only; dependency declarations
cannot guarantee provisioning for consumers. An analysis-generated executable is
not a repository bootstrap artifact. rules_uv is therefore not required. The resolver
runs through a Python launcher with a clean environment rather than a Unix shell
utility. Python snapshots and runtime descriptors record their host; generated
locks and installed package directories must not be reused across hosts.

The metadata importer normalizes Windows drive paths and inspects Windows command
quoting without invoking a shell. Native builds still require the SDK's system
prerequisites and Bazel's supported Windows symlink configuration. A Linux archive
requires its compatible system libraries; the adapter does not imply musl support.

**Validation levels:** fixture queries verify selection/materialization, and cquery
verifies compiler configuration analysis for all ten identifiers. Native builds on
macOS, Windows and non-x86 Linux remain unverified until exercised on those hosts.
Additional execution-platform registrations can select another worker for build
actions; repository provisioning/resolution still runs locally, while CMake is a worker action. See the execution-platform contract
below and ADR 0010.

Run the host checks directly (repository fixtures invoke isolated Bazel queries):

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 tests/unit/host_tools_test.py
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 tests/repositories/tools_manifest_test.py
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 tests/repositories/host_repositories_test.py
```

The latter two create temporary consumers and invoke only query/cquery. Existing
cache regression checks remain applicable. Native execution verification belongs
in platform CI. Agents may execute Bazel build and test; hardware execution requires explicit authorization.


## Execution Platforms And SDK-Owned Python

Repository acquisition and live dependency resolution run locally. BUILD selects the
firmware chip and CMake lifecycle. Each productive action resolves its SDK execution
toolchain, including compiler/CMake/Ninja and matching hermetic Python, on the Bazel
execution platform. Target transitions never choose a worker.

`execution_hosts` lists SDK tools.json host variants, not remote executor names.
Local host normalization is confined to repository acquisition. Standard @platforms
OS/CPU constraints perform execution matching; explicit ARM32 ABI and host-runtime
constraints describe additional compatibility requirements. Linux toolchains declare
the supported glibc >=2.28 contract; macOS declares >=11.0. Those defaults are
prerequisites, not machine detection. Platforms declaring musl or older macOS do not
match. Native local snapshots may require newer libraries; actual WHEEL validation
still runs at startup. The local operator inherits @platforms//host:host, with only
two explicit ARM32 ABI variants.

The SDK extension emits the internal `@esp_idf_sdks//:sdks.json` bridge. Its
schema-1 payload contains only direct canonical SDK anchors and execution-host sets,
sorted deterministically. Duplicate SDKs/hosts, invalid anchors and unknown fields
fail. Empty host sets retain source-only declarations. The bridge reads no SDK
files, interpreter artifacts, runtime installations or locks. It carries neither
Python policy nor resolved tool inventories. `local` is resolved by the execution
extension, which rejects conflicts with an equivalent explicit host.

The separate execution extension reads this bridge and then the selected SDK
metadata and inventories, avoiding a same-extension cycle. It shares physical
archives by full hash/host/layout and keeps payload inspection and semantic bindings
separate. Toolchain registration emits labels without reading installed runtimes;
the SDK source facade does not load host/registration implementation. All host
variants must satisfy the complete inspected machine/ABI/libc contract. Bridge
changes can repeat shared extension evaluation and broaden analysis; unchanged
physical specs retain their materialization boundary. Each action consumes only its
own runtime/toolset. Cross-host analysis is not execution, cache-hit or hardware
evidence. See [ADR 0010](../adr/0010-host-and-execution-platforms.md).

### Dependency Resolution And Materialization

Each SDK owns a selected Python major/minor and a complete generated dependency
snapshot. Each `ESP_IDF_CONSTRAINTS` record declares its Python version and
constraints URL. Series 5.0, 5.1 and 5.2 select 3.10; 5.3, 5.4, 5.5, 6.0 and 6.1
select 3.12. Host-interpreter Labels are derived from the versions using the
repositories explicitly imported by this module, not repeated in catalog records.
Selection reads the actual SDK metadata lazily, including for local sources.
Changing compatibility choices requires separate SDK/package evidence. The SDK
checker validates the actual interpreter; its minimum is not a complete package
compatibility matrix.

MODULE statically requests Python 3.10 and 3.12 through the public rules_python
extension and imports their host repositories. Python 3.12 is independently required
by reviewed bootstrap dependencies. The standalone default is 3.12; dependency
modules cannot set a consumer's default. SDK tools explicitly request their checked
version on the selected worker. Declaring a version does not eagerly download it,
and rules_python remains the sole interpreter registration authority.
Static checks keep catalog requirements, MODULE imports and the 3.10/3.12 runtime
unit matrix consistent.

For normal use, SDK declarations suffice. An SDK's optional `python_version`
overrides its catalog series version. Unknown local SDK series require an explicit
version. Version alone uses a statically available host binding; there is no global
SDK Python configuration, series override or default fallback.

For a version outside those bindings, provision it through rules_python and pass
its host Label explicitly on the SDK. The Label retains the declaring module's
repository mapping. The matching BUILD toolchain must also be available:

```starlark
python = use_extension("@rules_python//python/extensions:python.bzl", "python")
python.toolchain(python_version = "3.12", is_default = True)
python.toolchain(python_version = "3.13")
use_repo(python, sdk_python = "python_3_13_host")
idf = use_extension("@rules_esp_idf//esp_idf:extensions.bzl", "esp_idf")
idf.sdk(
    name = "custom_sdk",
    version = "6.1",
    python_version = "3.13",
    python_interpreter = "@sdk_python//:python",
)
use_repo(idf, "custom_sdk")
```

A complete SDK pair takes precedence over the catalog. Partial pairs and malformed
versions fail; version-only requests without a static binding fail with a request
for an explicit interpreter and matching BUILD toolchain. All selections must pass
the SDK checker and constrained package resolver. An explicit binding for one SDK
does not replace another SDK's host binding.

This example illustrates configuration, not SDK compatibility certification.
Repository processes need concrete host files before BUILD analysis; they cannot
resolve `ctx.toolchains` or use an interpreter produced by a BUILD action.
rules_python registers requested interpreters through its own hub. The generated
SDK action tools are standard py_binary targets selecting the checked version
through normal toolchain resolution. Unix uses the script bootstrap with explicit
interpreter arguments; Windows uses upstream's native launcher/bootstrap. Both
set no-user-site/no-bytecode environment flags and use the actual worker's declared
interpreter with complete runfiles.
Worker binaries use the import host for standard launcher construction, while
retaining the worker's target interpreter and execution platform for SDK actions.
This keeps Bazel's packaging helpers independent of a C++ cross-compiler for the
worker. Local SDK binaries keep ordinary preparation selection.
A thin SDK binding forwards FilesToRunProvider, lock arguments and provenance;
ordinary and template actions execute that provider without reconstructing Python
import paths. A static checked entry validates the lock/version before dispatch. A custom BUILD
toolchain alone does not alter the earlier repository binding. Root registrations
retain priority, and execution-platform registration belongs to the consumer.

Bootstrap interpreter selection is independent. `python_tools.configure` accepts a
complete interpreter/python_version pair alongside mirror and host configuration.
Root pairs override dependency defaults; partial or ambiguous pairs fail. Compiler
inspection uses this bootstrap through the isolated process adapter and observes
its complete interpreter, parser and script inputs. No interpreter identity enters
the semantic target-payload digest.

The internal graph is explicit binding -> local live resolution -> stable lock and
projections -> hash-bound artifact plans -> independent binary/backend/source
materialization -> runtime. A common isolated process adapter supplies tracked
interpreter/import inputs. uv resolves the SDK requirement/include graph and current
constraints. Pip reports select concrete SDK artifacts; Bazel verifies their SHA-256
downloads. A small public PyPA installer adapter materializes wheels and inventories
all data without resolving dependencies or executing foreign modules.

Only esptool/future source builds are permitted, using the SDK-locked setuptools
backend without dependency downloads. For workers these builds run on the import
host, and both their resulting wheels and the host-selected backend must pass pure
Python filename, metadata and native-library inventory checks. All other packages
require prebuilt wheels selected for the dependency platform. Worker
resolution refreshes the local base and constrains shared versions. Platform-specific
conditional packages may differ. Complete interpreter, scripts, metadata, native
libraries and auxiliary files remain action inputs. Startup validates the snapshot
and compatible wheel tags before SDK work.

Module-owned bootstrap and inspector requirements are fixed independently of SDK
snapshots. Public rules_python compatibility repositories select compatible host
wheels from the index and generate metadata dependencies without a custom
package allowlist. Every active dependency must be in the reviewed inventory;
there is no separate URL JSON or host-suffix table. Fixed test dependencies use a
development-only pip.parse hub for both supported minors. SDK locks remain in
lazy repositories to preserve per-server freshness and stable projections. Their
repository-contents cache can avoid materialization. A missing bootstrap contents
entry can require index/wheel downloads through the compatibility API; Bazel's SDK
artifact download-cache guarantee does not extend to that fallback.

### Index Configuration And Freshness

The SDK's primary mirror applies to uv resolution and pip artifact selection:

```starlark
idf.sdk(name = "image_sdk", version = "6.1",
        package_index = "https://sdk-mirror.example/simple")
```

An optional module-tooling mirror is configured independently:

```starlark
tools = use_extension("@rules_esp_idf//esp_idf:python_tools.bzl", "esp_idf_python_tools")
tools.configure(index_url = "https://tooling-mirror.example/simple")
```

Root tooling configuration overrides dependency defaults. URLs contain no secrets;
ambient pip/uv variables do not choose SDK indexes. A new server refreshes selected
live constraints and package resolution; tracked inputs can also invalidate them
within one server. This is demand-driven freshness, not action-time polling. Errors
fail instead of reusing stale snapshots. Equal locks and implementations permit
stable downstream reuse. See [ADR 0005](../adr/0005-live-python-resolution.md).

### Package And Local Operator Ownership

Packages retain SDK/release/Python provenance without operator dependencies.
`@image_sdk//tools:flash` binds its SDK and local runtime directly, checks package
provenance, and merges only that command's complete runfiles. The SDK source
`:sdk` has no operator edge, including in unconfigured source queries. Shared
helpers own launcher/runfiles/environment mechanics; each command declares its own
capabilities and settings. Adding a command does not alter existing image or
command dependencies. The execution declaration bridge supplies worker toolchain
provisioning independently of local commands.

### Release Selection And Local Sources

Each `idf.sdk` requires a unique `name` and accepts one of these modes:

| Inputs | Result |
| --- | --- |
| Neither version nor source labels | Error: explicit selection required |
| `version` only | Exact catalog release, with optional `v` prefix |
| `source` and `constraints` labels | Referenced SDK and constraints, without SDK/constraints downloads |

`version` and source labels are mutually exclusive. Both labels must be supplied
together. Unknown releases list the available versions. ESP-IDF majors 5 and 6 are accepted;
new releases require reviewed catalog entries and compatibility checks.
The catalog includes published stable, patch and beta/RC releases in the 5.0–5.5
and 6.0–6.1 series. Each release uses a full archive with submodules. Constraints
use a moving URL per major/minor series; current bytes feed live resolution; a missing
series mapping fails without fallback. Equivalent X.Y and X.Y.0 selectors use one
catalog entry. Branch names and `latest` are not version selectors.
Version ordering compares numeric major/minor/patch, then beta, rc and final,
then the numeric prerelease counter. Thus 6.1-beta1 is newer than 6.0.3.
There is no implicit consumer SDK. The module's test SDK is development-only.
All source modes provide the same descriptors; duplicate instance names and their
generated source/constraints repository collisions fail.

For local SDK sources, both attributes accept single-file labels. `source` must point
to the SDK root's `Kconfig`; its parent directory is the SDK root. `constraints`
points to the actual corresponding constraints file. For example:

```starlark
idf.sdk(
    name = "esp_idf",
    source = "@local_esp_idf//:Kconfig",
    constraints = "//constraints:espidf.constraints.v6.0.txt",
)
```

A checkout inside the workspace can instead use `source = "//vendor/esp-idf:Kconfig"`.
For an external checkout, make it visible to Bazel in the root MODULE:

```starlark
local_repository = use_repo_rule(
    "@bazel_tools//tools/build_defs/repo:local.bzl",
    "local_repository",
)
local_repository(name = "local_esp_idf", path = "/opt/esp/esp-idf")
```

The checkout needs a repository marker (`REPO.bazel`, which may be empty) and a
root `BUILD.bazel` exporting the anchor:

```starlark
exports_files(["Kconfig"], visibility = ["//visibility:public"])
```

Export the constraints file from its own package as well. Labels must resolve to
source files available during repository setup, not build-generated outputs or
filegroups. The caller supplies the matching constraints; compatibility is checked
by the subsequent Python resolution and SDK checks.

The SDK wrapper validates the required structure and numeric version from
`tools/cmake/version.cmake`, tracks changes to the SDK tree and constraints, and
writes its own Bazel metadata without modifying the original SDK. Its `tools/cmake`
directory contains individually linked entries so upstream writes response files
into the import build directory. A recognized
release in `version.txt` must agree with the numeric metadata. Custom development
revision strings remain available through the preserved `version.txt`; descriptors
use the numeric version plus `-local` when no exact release can be identified.
Internal metadata records whether sources came from the catalog or labels and
retains original provenance. Every instance exposes the same semantic SDK facade.
BUILD consumers access its matching constraints through `@<sdk>//:constraints`.

`rules_esp_idf` registers no SDK/constraints downloads in label mode. A referenced
repository may have its own download policy. Compiler, Python and package provisioning
remain separate and may still access the network.

Catalog release entries contain `url` and `integrity` for the immutable full SDK
archive. The prefix derives from `esp-idf-<normalized-version>`. A separate series
table supplies the moving constraints URL. A local non-reproducible repository
fetches current constraints and records their observed digest; these bytes feed
live SDK resolution. The rules module stores no constraints file or fixed integrity.
To add a release, verify its official asset digest/layout, select its correct
constraints series and validate its tool metadata and Python compatibility. SDK
archive mismatches fail; custom source/constraints selections use paired labels.

The separate public `esp_idf_tools.toolset` extension exports a schema-2 selection
request through `@<selection>//:request`, using an explicit SDK anchor/chip/host and
optional exact per-tool versions. It is an inspection/selection API, not an
executable distribution or an SDK tag attachment. `idf.sdk` accepts no toolset,
compiler/CMake/Ninja file override or versions attribute.

The execution extension derives candidate chip toolsets from its source toolchain/SoC
metadata and the compiler targets declared in its tool manifest. Preview source
stubs without a compiler do not create toolsets. A configured SDK provider selects
the BUILD chip's bindings. Physical
archives share by full hash/host/layout. Compiler inspection/compatibility remains separate from physical extraction.
The registry's chip-selectable tool bindings do not materialize compilers for
unselected chips merely to generate runtime metadata.

Tool selection interprets manifest versions 1, 2 and 3, ordered platform overrides,
all/any target-host records, recommended versions and export layouts. Only CMake,
Ninja and the chip's main GCC are build roles; always-installed developer/debugger/
ULP tools do not become automatic dependencies. Missing/ambiguous/unsupported roles
fail. Xtensa archives can contain several executable prefixes. The backend supports
SDK-described RISC-V/Xtensa with a compatible v1/v2 adapter; downloadability is not
image validation. Configure-owned response/specs files are portable artifacts in
the support tree and real compile/link inputs. Recognize newlib/Picolibc layouts.

The normative [live-resolution contract](../adr/0005-live-python-resolution.md)
specifies per-server reuse, clean inputs, a hash-pinned metadata backend with
automatic build isolation disabled,
network-failure behavior and the separate content-cacheable snapshot. In particular,
`--lockfile_mode=error` does not freeze resolution, and failures never silently use
a previous package set.

Python initialization follows the SDK-owned repository graph described above.
Complete interpreter/package inputs, live refresh and runtime startup validation
apply equally to repository imports and BUILD actions. No consumer initialization
files are required.

## Native CMake Producers

One File API/Ninja snapshot supplies compilation and native custom-command metadata.
Output/phony traversal preserves explicit, implicit, order-only and validation edges,
multiple outputs, command order and working directories. Concrete imports, SDK and
manifest references use the same late CMake interpretation. Python and CMake are
worker-selected tools; scripts/data use declared File bindings. Unknown executables,
unsupported shell syntax, missing/duplicate/cyclic producers and escaped outputs fail.
Native signing requires a separate supported key/execution contract.

Registered publication Files may also be written by a CMake UTILITY target without
an OUTPUT/BYPRODUCTS declaration, as used by the SDK SPIFFS generator. The importer
binds the exact registered output operand to one utility command from the same
File API/Ninja snapshot. Multiple matching commands fail; no script, partition or
target name selects the producer. The utility command's Ninja sentinel is not a
regular output. Existing output-addressed producers retain their identities.
`esp_idf_config` exposes `esp_idf_native_publication` for requesting these native
data artifacts without compiling firmware. Imported source/resource inventories
remain conservative Configure inputs; stable projected recipes preserve downstream
reuse when that configuration repeats.

FATFS raw and wear-levelling producers use the same binding. SDK default timestamps
remain unchanged. For `PRESERVE_TIME`, declare `esp_idf_config(file_timestamp = ... )`
with nonnegative UTC Unix seconds. This explicitly supplies one timestamp for the
input files/directories; it does not preserve undeclared host ctime. The SDK's FATFS
generator receives that metadata through a scoped Python adapter, with UTC date
conversion on every host. Missing metadata fails before generation. The setting is
bound only to affected publication recipes, outside Configure and firmware actions.

Compile-order phony aliases may name CMake-created directories whose `OBJECT_DIR`
metadata matches actual compiler outputs. These build-tree directories introduce
no generated File or recipe. Missing/unrelated paths and direct generator File
dependencies still require their ordinary producer bindings.

EspIdfGeneratorPlan selects active component producers and emits one canonical recipe
per connected closure. Directory-action expansion schedules independent
EspIdfGenerateSources actions without creating labels or parsing JSON in Starlark.
Each action receives only its recipe, complete source/configuration bindings and
selected tools/runtime. Native mbedTLS bundle generation and target_add_binary_data
embedding use this path; the partition chain remains separately demand-driven.
Ninja/CMake never execute a hidden build. Existing linker-specific recipes retain
their archive-dependent link stage.

Stable relative aliases prevent random scratch paths from entering native assembly
comments. Native outputs are checked as regular Files inside their producer's
scratch tree and copied into declared artifact trees. Consumers use bounded lexical
artifact paths and accept Bazel's sandbox symlinks for declared input Files;
package placement, size and byte validation remain mandatory. Support copying and
generated regular Files feed the existing compiler input projection.
Payload changes can rerun their own closure and dependent units;
unrelated producer recipes remain byte-identical. Complete tool/runtime changes
can still invalidate broadly. No persistent workspace or private cache is added.

## Components And Images

Load aggregate `@rules_esp_idf//esp_idf:defs.bzl` or the matching individual rule
files. Public provider types are exported through `esp_idf/providers.bzl`.

| Rule | Responsibility |
|---|---|
| esp_idf_component | Native source/header/options/dependency declaration |
| esp_idf_dependency_group | Declaration-only deps with optional execution-time Kconfig conditions; no compilation or archive |
| esp_idf_import_component | Explicit CMakeLists interpretation and complete source catalog |
| esp_idf_import_project | Exact ESP-IDF CMake project entry and complete source inventory |
| esp_idf_project | Action-free project name, topology, imports and explicit inputs |
| esp_idf_config | Independent Configure and demand-driven native layout/publication actions; explicit project/SDK/defaults |
| esp_idf_embed | Declare one BINARY/TEXT resource, resolved by an image |
| esp_idf_image | Select chip, compile selected closure, link ELF/map and convert BIN through separate actions |
| esp_idf_partition | Assign an image/data payload to a named partition and enforce its bounds/table contract |
| esp_idf_package | Assemble checked partitions, their primary table, native publication artifacts and flash manifest |

### Native Declarations And Manifests

`esp_idf_component` accepts `srcs`, `hdrs`, `deps`, `local_deps`, `includes`,
`local_includes`, `defines`, `local_defines`, `copts`, `cxx_standard`,
`component_name`, `kconfigs`, `project_kconfigs`, `kconfig_inputs`,
`linker_fragments` and `alwayslink`. Header-only and empty nodes remain valid.
Components do not compile when built alone.

`srcs` declares translation units and local textual/additional Files. Only the
case-sensitive extensions `.c`, `.cc`, `.cpp`, `.cxx`, `.s` and `.S` compile
independently; unknown extensions are additional inputs, never implicit C.
`hdrs` declares public Files/filegroups regardless of extension and never compiles
them independently or implicitly exports their parent directories. Internal
headers belong in `srcs`. Neither include attribute collects additional Files.

`includes` exports ordered logical directories; `local_includes` resolves the
same way but affects only the owner's compilation. For a normalized entry such
as `include`, analysis examines directory ancestors of the owner's declared
`srcs`/`hdrs` Files. A full directory-segment suffix match identifies a logical
repository-relative directory: `include` matches
`components/plugins/include/nested/api.h` at `components/plugins/include`.
Only those declared Files participate, not dependency inventories, CMake or
filesystem searches. Multiple Files/filegroup members under the same directory
are one match. More than one independent matching directory/repository fails
with all candidates; use longer relative paths to disambiguate directories.
If different repositories have identical logical directory paths, split them into
separate component declarations and consume their explicit public interfaces.

The rule projects the selected directory using actual Bazel File metadata, so
repository aliases and generated outputs require no user-written execpaths.
Original and generated Files with the same repository-relative directory share
one logical identity. Their physical search directories appear source-first,
then generated; ties use lexical physical-path order. Attribute order is
preserved with stable deduplication. Header contents never determine paths.

With no declared match, entries retain package-relative meaning. Dot and paths
containing a `..` segment always retain package-relative meaning and are
lexically normalized; they do not infer a common component root. Absolute paths,
backslashes, colons, NUL, Make-variable expressions and execution-root escapes
are rejected. TreeArtifact contents are unknown during analysis and cannot
establish matching nested directories; an unmatched path uses the same
package-relative fallback. Generated regular headers should expose their desired
logical directory in their output paths.

```starlark
esp_idf_component(
    name = "plugins",
    srcs = ["@sdk_sources//:components/plugins/plugins.c"],
    hdrs = ["@sdk_sources//:components/plugins/include/plugins_api.h"],
    includes = ["include"],
)
```

Public header interfaces and conservative compiler-input bindings are separate.
A public header's provider retains its declared implementation/textual candidates
for indirect and macro includes, without turning those candidates into public
headers or exporting local search paths. This is not rules_cc-style header access
enforcement; complete conservative inputs remain required.

Public `deps` export consumed public interfaces. `local_deps` participate in the
owner's compilation and transitive link closure without re-exporting consumed
headers/defines/SDK interfaces. A dependency's own local settings stay local to
that dependency. `local_includes` and `local_defines` do
not propagate. All dependency kinds retain cycle, SDK, Kconfig and manifest checks;
a local edge is not an acquisition bypass. Public reachability through another
path still exports that interface. Original SDK/manifest private scopes retain
upstream semantics. A manifest on `local_deps` contributes all of its requirements
to the owner without exporting them, including its original public requirements.

### Dependency Groups

`esp_idf_dependency_group(name, deps = [...], kconfig_conditions = [])` groups
supported declaration dependencies, including other groups, SDK descriptors, CMake
imports, manifests, resources and supported CcInfo libraries. It has no source,
local_deps, SDK, chip or toolchain attributes and registers no firmware actions or
archive. Empty conditions are unconditional; otherwise every condition must match
resolved Kconfig. The matching branch supplies dependencies and exported interfaces;
a false branch supplies neither. All candidate labels and Files remain declarations
available to analysis and planning.
The consuming component chooses whether the group belongs in deps or local_deps.
Each member retains its own local boundaries and compile/archive identity.
Configuration and image root lists accept groups; late configuration obligations
remain rejected at the image boundary. Normal visibility, testonly and select rules
apply to the real graph edges.

Every SDK facade exports `:components` as an esp_idf_dependency_group and individual
`//components:<name>` descriptors. Individual selection requires that component to
be available in the resolved SDK/chip/Kconfig/project catalog. The aggregate selects
all available builtin SDK candidates in that context, including configuration-only
interfaces, without selecting unrelated external import/managed candidates. A
restricted bootloader catalog remains restricted. Foreign SDK identities fail.
SDK requirements remain transitive; explicit users choose roots, not every member
of the dependency closure. Aggregate selection can increase compilation, header
contexts, archive/link work and cache storage; it never implies alwayslink.

```starlark
esp_idf_dependency_group(name = "drivers", deps = ["@image_sdk//components:esp_driver_gpio"])
esp_idf_component(name = "app", srcs = ["app.c"], local_deps = [":drivers"])
```

### Embedded Resources And Certificates

```starlark
load("@rules_esp_idf//esp_idf:defs.bzl", "esp_idf_embed", "esp_idf_component")
esp_idf_embed(name = "favicon", src = "//assets:favicon.ico", mode = "binary")
esp_idf_embed(name = "server_ca", mode = "text", src = "//assets:root.pem", logical_name = "ca_cert.pem")
esp_idf_component(name = "application", srcs = ["main.c"], local_deps = [":favicon", ":server_ca"])
```

`esp_idf_embed` accepts `src`, `mode` (`binary` or `text`, default `binary`) and
`logical_name` (default the resolved File basename). PEM Files use mode = "text".
These are context-independent declarations,
consumed through component `deps`/`local_deps` or project `deps`. Their resource-only graph
projection does not add Kconfig/manifests to Configure. Their
DefaultInfo exposes the original File, not precompiled host objects.

Logical relative names use the upstream C identifier conversion for the exported
name, `_binary_<name>_start`, `_binary_<name>_end` and `<name>_length`. TEXT appends
NUL excluded from the length; the end symbol follows it. BINARY retains all bytes.
The image creates one worker-bound `EspIdfEmbedData` action per declaration, then
normal ASM compile/archive actions using CMake-derived ASM settings. Generated
Files and empty payloads are supported; directory/multi-file expansions and
traversal names fail. Each resource target owns its archive, independently of
consuming components; migrate archive-specific linker mappings accordingly.
Repeated edges deduplicate by declaration label. Selected
resource declarations with overlapping symbol aliases fail during planning;
exclusive branches may share names. Normal archive selection and GC apply.

The SDK trust bundle follows the complete native mbedTLS producer chain, including
its native binary-data embedding command. MBEDTLS_CERTIFICATE_BUNDLE and related
Kconfig values select its data and options. Public PEM resources remain separate;
they do not alter SDK trust-bundle configuration.

Pure resource nodes/edges and separately declared payload bytes do not enter the
Configure projection. Empty resource-only local edges are omitted canonically.
Manifest inputs follow typed declarations, not filenames; embedding a YAML file
does not register it as a manifest. SDK-owned payloads also belong to its conservative SDK
inventory: editing a mutable SDK can rerun Configure. Inactive resource producers
may execute as planning inputs, while inactive units/archives are not compiled.

`linker_fragments` are explicit ldgen inputs of active components. Fragment contents
stay outside configure/compiler inputs and are interpreted within linking.
`alwayslink` retains the native archive's members with scoped linker state; ordinary
CcInfo behavior and SDK archive ordering remain unchanged. Active native fragments
and ordinary/native whole archives participate in the same SDK-derived link plan.

`kconfigs` and `project_kconfigs` are label lists for the two upstream Kconfig
root roles: component-menu and top-level project-menu definitions respectively.
Both define symbols in the same project-wide configuration. They do not establish
public/private symbol scopes. `kconfig_inputs` is a label list of
additional Files reached by source/rsource and other Kconfig input edges. These
Files are declared parser inputs, not automatically sourced roots. Filegroups and
normal generated File producers are supported. All three attributes are also
available on `esp_idf_project` with the same role and File resolution.

Explicit Files in other packages receive portable logical root bindings; no
undeclared filesystem discovery is permitted. Configurations collect the transitive
declared candidate graph, including possible conditional branches, before preliminary
Kconfig/manifest evaluation. Definitions gating their own components must already
exist. CMake v1/v2 and final native Kconfig materialization use the same roots and
roles. Harness wrappers source original files to preserve relative includes.
Every project explicitly binds the definitions required by its own config.
Equal root Files are deduplicated deterministically; contradictory component/project
roles fail. Project deps declare the complete candidate graph before configuration.

Deps may include other native declarations, SDK name descriptors, imports, manifests
and supported CcInfo targets. SDK identity is retained and checked. A generated
library is owned by its providing package, not by a protocol-specific ESP wrapper.
Keep ABI defines consistent across generated bindings, runtime and consumers.

```starlark
load("@rules_esp_idf//esp_idf:defs.bzl", "esp_idf_component", "esp_idf_dependency_group", "esp_idf_kconfig")
esp_idf_dependency_group(
    name = "optional_feature",
    kconfig_conditions = [esp_idf_kconfig.equals("FEATURE_ENABLED", True)],
    deps = [":feature"],
)
esp_idf_component(
    name = "application",
    srcs = ["main.cpp"],
    hdrs = ["application.h"],
    cxx_standard = 17,
    deps = ["@managed_components//:components", ":optional_feature", "//generated:library"],
)
```

The owning project includes `:application` in deps. Register each managed root
manifest File in MODULE; its native component name is bound in BUILD. The repository catalog
owns those Files; BUILD references retain their root context and source provenance.
Only active BUILD roots enter the offline SDK solver. Managed sources use
`@managed_components//:components` or an identity-specific reference in deps.
Source versions, active
constraints and public/private edges are checked against final CMake Kconfig values.
Convergence includes source versions, conditions and active roots, not names alone.
Unknown final symbols, dependency conflicts, cycles and nonconvergence fail.
A bootloader project declares its own component roots and imports.

Use unprefixed resolved Kconfig keys such as FEATURE_ENABLED. The public
esp_idf_kconfig namespace is available from defs.bzl or kconfig.bzl:

| Helper | Contract |
|---|---|
| equals(symbol, value) | Exact bool/int/string comparison against the resolved value; no truthiness or bool/integer coercion |
| all_of(conditions) | Every operand matches; empty list is true |
| any_of(conditions) | At least one operand matches; empty list is false |
| not_(condition) | Negation; a preliminary unknown stays unknown |

```starlark
esp_idf_dependency_group(
    name = "transport",
    deps = [":network"],
    kconfig_conditions = [
        esp_idf_kconfig.any_of([
            esp_idf_kconfig.equals("TRANSPORT_WIFI", True),
            esp_idf_kconfig.equals("TRANSPORT_ETHERNET", True),
        ]),
        esp_idf_kconfig.not_(esp_idf_kconfig.equals("RECOVERY_ONLY", True)),
    ],
)
```

Helpers return opaque canonical strings. The rule's configurable string-list
attribute validates bounded schema-1 postfix programs (4096 instructions per group)
during analysis. Preliminary selection uses three-valued logic: false AND unknown
is false, true OR unknown is true, and otherwise unknown remains unresolved. Only
true groups activate. Final selection rejects every missing symbol in a reached
group, even in a decisive OR/AND; false parents hide their unvisited descendants.
An independent active edge still selects a shared member. Candidate Kconfig roots
remain available before branch selection. False branches contribute no compiled
nodes/public interface, but their declared Files can remain action inputs. Earlier
repository acquisition or generated-File preparation is not pruned by this promise. Native `select()` works for analysis-time input
settings in deps and local_deps. Resolved Kconfig values are action results: Bazel
must finish selecting dependencies before it can execute Configure. Exporting these
values as condition labels would require analysis to read its own execution result,
creating a phase cycle. Consequently no Kconfig condition labels are exported;
`esp_idf_dependency_group` performs that selection during execution. Moving
Kconfig into repository evaluation would violate BUILD ownership, image-specific
configuration and the source/configuration cache boundary. Unknown late conditions
and cycles/missing declaration edges fail.

### Ordinary C/C++ Libraries

A source aspect collects supported cc_library sources, headers and public CcInfo
contexts through ordinary deps. The backend recompiles those declarations for the
configured machine; host analysis archives are not used as image inputs. Retain
quote/system includes, public/local defines, own copts/linkopts and alwayslink.
Generated Files retain their ordinary producer actions. Optimization follows Bazel
mode; native components retain SDK application settings and explicit C++ standards.

Non-source CcInfo provides already-target-compatible static inputs. Prefer static
then PIC-static archives, deduplicate diamonds and merge alwayslink to its strongest
request. Ordinary and local archives are grouped before SDK archives for reverse
references, with whole-archive state properly scoped. Include ordinary archives in
ldgen. Dynamic/interface-only libraries, linkstamps and LTO inputs are unsupported
by this static-input path. The source bridge is a declared subset, not every native
C++ feature/transition. Prebuilt ABI provenance remains consumer-owned.

### Images, Partition Tables And Checked Publication

`esp_idf_image(config=..., chip=...)` owns generation, planning, independent
compiler/archive templates, linking and BIN conversion. Project declarations own
all native, imported, ordinary and resource roots. DefaultInfo contains ELF/MAP/BIN
under `<image-target>/<image-basename>.*`. Project names and versions remain native
metadata rather than analysis-time output naming inputs. `esp_idf_elf` stops at
linking; `esp_idf_binary` requests conversion.

```starlark
esp_idf_image(name = "image", config = ":factory", chip = "esp32c5")
esp_idf_image(name = "bootloader_image", config = ":bootloader", chip = "esp32c5")
esp_idf_partition(name = "factory_partition", image = ":image", partition = "factory")
esp_idf_partition(name = "ota_partition", image = ":image", partition = "ota_0")
esp_idf_partition(name = "bootloader_partition", image = ":bootloader_image",
                  layout = ":image", partition = "bootloader")
esp_idf_package(name = "package", partitions = [":bootloader_partition", ":factory_partition"])
esp_idf_package(name = "ota_package", partitions = [":ota_partition"])
```

Each configured config registers one native layout producer projection and table
publication action. Images forward the same `EspIdfPartitionTableInfo`, so several
image targets sharing a configured config also share its layout artifacts. The
`esp_idf_partition_table` image/config output group requests the native binary;
`esp_idf_layout_evidence` exposes its descriptor. Neither group requires image
compilation. Registration alone does not execute these actions. Normal config
DefaultInfo contains only model/support outputs; normal image DefaultInfo contains
only ELF/MAP/BIN.

Native Kconfig selects PARTITION_TABLE_FILENAME and CMake determines the actual
CSV and producer closure. Standard tables belong to the SDK inventory; custom
resources are explicit project `cmake_inputs`. Logical paths follow their project
binding, including external/generated regular Files. Conflicting destinations,
TreeArtifacts, traversal and harness collisions fail. No CSV rewriting or inferred
replacement table is performed. A requested layout without a native producer fails.

The native table action parses actual binary bytes using the selected SDK. Its
schema-3 descriptor binds source provenance, CSV/binary digests, SDK/release,
flash/layout/security settings and normalized primary bootloader/table selectors.
Normalization changes no on-device bytes.

`esp_idf_partition` requires `partition` and exactly one of `image` or `src`.
Without `layout`, an image supplies its own native layout. Optional `layout`
references another image for a distinct context; raw `src` requires that reference.
The referenced image supplies configured layout handles, not compiled artifacts.
An imported non-OS image without a table producer normally selects its app image's
layout. That explicit relation belongs to checked placement, not configuration or
compilation. SDK/chip mismatches fail.

Shared config contexts reuse the table directly. A different config owns an
`EspIdfLayoutCompatibility` action: its actual native table must match the selected
descriptor/binary. Without a producer, its physical flash/layout/security
constraints must match; unused table-source selection and filename values require
no CSV binding and are excluded from that comparison. Other layout/security
settings remain conservatively checked. It emits a schema-1 proof binding model,
selected descriptor/binary and actual native bytes when present. No table is copied or synthesized.
The placement's layout-evidence group requests only the descriptor or proof, with
no image compilation. Producer presence is determined during execution.

Applications require app partitions. Fixed-placement native policies check the
primary bootloader. Raw data cannot replace executable images or the primary table.
Empty/oversized images, unsupported encryption, unknown names, incompatible
settings and stale proofs fail. Schema-5 placement evidence binds table/model/BIN
and optional compatibility-proof digests, selected partition, bounds, policy and
output name. Package assembly recomputes the checks against declared inputs.
The partition action produces only `validation.json`, included in DefaultInfo so
a direct partition build runs the check. Its provider forwards original BIN/ELF/MAP
Files, the selector and proof. It has no `output_dir`, BIN copy or firmware aliases.
One compiled image can have several independent checked placements.

`esp_idf_package(partitions=..., output_dir=...)` requires nonempty checked
partitions with matching SDK/chip and exact layout/source/binary contracts. Sorting
only canonicalizes processing. The primary table is included once. Native
publication trees from all contributing image/layout configs supply actual
auxiliary artifacts, including OTA initialization when present. Missing producers
create no placeholder. Filename/region conflicts, overlaps and incompatible native
artifacts fail. A package consumes original image Files and validation reports as
explicit action inputs. Only this publication boundary creates stable file aliases,
using symlinks for explicit BIN/ELF/MAP artifacts. A single-partition OTA publication
uses the same package rule; its application BIN is the OTA payload, while table,
manifest and native initialization files remain package metadata/flash artifacts.
Operator settings enter no artifact actions.

### RAM Images

Select `CONFIG_APP_BUILD_TYPE_RAM=y` through an explicit defaults File on the
image's `esp_idf_config`. The usual `esp_idf_image` rule produces ELF/MAP/BIN;
`esp_idf_elf` and `esp_idf_binary` retain their existing output-group behavior.
For example, with an existing project and selected SDK:

```starlark
esp_idf_config(
    name = "ram_config",
    sdk = "@esp_idf//:sdk",
    project = ":project",
    build_system = "v1",
    defaults = ["sdkconfig.ram.defaults"],  # CONFIG_APP_BUILD_TYPE_RAM=y
)
esp_idf_image(name = "ram_image", config = ":ram_config", chip = "esp32c3")
```

This path requires the SDK's `APP_BUILD_TYPE_RAM` option and a selected native
`elf2image` producer. ESP-IDF introduced that option with automatic BIN generation
in 5.1; the 5.0 `APP_BUILD_TYPE_ELF_RAM` mode is outside this contract. SDK/chip and
CMake backend combinations still require their own integration validation. The
SDK describes RAM application builds as experimental.
See [RAM execution coverage](../testing.md#ram-image-execution) for the declared
matrix, executed cases and cache/hardware limits.

The importer preserves the SDK conversion arguments. Resolved RAM configuration
permits the absence of a flash size-check producer and records
`size_policy = {"type": "ram_application"}` in the canonical model. A matching
flash size check remains an error; missing/ambiguous conversions and unsupported
side commands still fail. There is no inferred RAM mode from a missing check.

The SDK linker checks static placement against its selected RAM regions. This
does not establish runtime stack/heap sufficiency. Use the BIN with a compatible
UART RAM loader, or the ELF with the SDK's target-specific JTAG initialization.
RAM loading is separate from the module's flash command. Checked image placement,
cross-config layout compatibility and package revalidation reject RAM images
before accessing flash settings, including for `APP_BUILD_TYPE_PURE_RAM_APP`.
Normal image builds do not request partition-table or flash-publication actions.

### Flash Package And Operator Runtime

```starlark
esp_idf_image(name = "boot", config = ":bootloader", chip = "esp32c5")
esp_idf_partition(name = "boot_entry", image = ":boot", layout = ":image", partition = "bootloader")
esp_idf_package(name = "package", partitions = [":boot_entry", ":factory_partition"])
```

Packages consume nonempty checked partitions with matching SDK/chip. Execution compares
all actual table descriptors/binary hashes and revalidates placement evidence.
Different application configurations may coexist only when resolved layout and flash
contracts match. The primary table is included once as partition_table.bin.

Configure captures one output-indexed native producer DAG. Artifact bindings name
an output or declared source File, its semantic role and source provenance;
publication metadata supplies placement and validation contracts separately.
Native flash registrations discover auxiliary artifacts, independently of target
names or binary suffixes. A small SDK policy adapter identifies application,
bootloader, layout and OTA placement semantics. The app and bootloader registrations
bind to the existing Bazel image pipeline; their native compiler/linker builds and
all hardware targets are never executed by the producer adapter.

Compile, layout and publication planning select separate demands from the shared
index. Each connected native command closure becomes an independently cached action
with explicit worker tools, complete script inputs and only configuration support
it reads. Source File bindings are copied through declared artifact actions.
Layout validation consumes its own projected tree; it never depends on the complete
publication tree. Multi-output commands execute once per projected action. Stable
output identities preserve unrelated action names when another producer changes.
Unknown tools, unsupported shell commands, signing or encryption fail explicitly.

A publication tree always has a schema-2 index. An absent registration produces an
empty artifact list, with no placeholder binary. Packages gather these trees from
all image and table configurations, including the application when a bootloader sorts first.
Generic data contracts validate partition type, optional subtype, offset, encryption
and bounded or exact size. The SDK's OTA registration requires data/ota and exact
size; a filesystem or other data artifact can use a bounded size contract.
Equal native outputs deduplicate; different bytes/metadata, explicit partitions at the
same offset, path collisions and region overlaps fail. Native filenames preserve
the output's build-relative path below native/. No partition-name heuristic or
blank_ota_data target whitelist exists in package assembly.

Applications, bootloader and ordinary data remain explicit checked partitions. A
standalone OTA application BIN does not request or include initialization data.
Flashing a complete package writes every listed file, including OTA initialization
when present. DefaultInfo/runfiles contain flasher_args.json, explicit BIN/ELF/map,
partition_table.bin and the native artifact tree. The package action consumes these
artifacts and evidence plus complete selected build tools, with no operator files.
The graph has no reverse image dependencies or analysis-time reads of CMake results.
Different configuration owners may have separate actions even for equal bytes.

Run the selected SDK's local command:

```sh
bazel run @image_sdk//tools:flash \
  --@rules_esp_idf//tools:package=//app:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0
```

The executable fixes the SDK. The package label flag forwards real providers;
SDK identity, release and Python snapshot must match the command's runtime. The
port setting binds one nonempty serial device. The source `:sdk` stays independent
of executable dependencies. Each command has a dedicated implementation and binds
exactly its own capabilities. No global command dispatcher or operator registry is
involved. Consumers declare no flash rule and no runtime flag.

The manual command rejects missing package/port settings and provenance mismatches
before device access. The package flag uses Bazel's native provider forwarding
and alias semantics; packages intended as public command entry points should use
ordinary public visibility. Apparent repository aliases use normal label resolution. The package is a Bazel dependency,
never a positional program argument or string parsed into a label by the launcher.

Incoming package/runtime transitions and Python action tools clear `//tools:package`
and `//tools:port` after package target resolution. Otherwise equal direct and
command-selected packages retain normalized artifact paths. Runtime normalization
also selects local OS/CPU/ABI and snapshot Python, clears ESP machine/context/request
state and disables Python zip mode. It retains chip; cross-chip runtime preparation
reuse is not promised. Moving labels/implementations can invalidate existing
analysis/actions once without changing physical archive identities.

Shared private helpers preserve complete runfiles, RunEnvironmentInfo and Windows
.exe/adjacent bootstrap behavior. The launcher rejects all program arguments,
validates the complete snapshot and resolves every package file before device
access. RunEnvironmentInfo freezes the port as RULES_ESP_IDF_FLASH_PORT; the process
constructs esptool --port internally. The port and operator code enter no
firmware/package/runtime artifact action. Building the command only prepares its
executable/dependencies; running it performs hardware access. See
[the command architecture](../adr/0012-operator-local-flashing.md).

## Providers And Canonical Artifacts

The internal canonical model uses schema 8 and a neutral `build` profile for one
configured BUILD declaration. Project metadata fields are `project_name` and
`project_version`; SDK/package version schemas retain their upstream names.
Providers remain direct File/declaration contracts, not callable build stages.


| Provider | Contract |
|---|---|
| EspIdfSdkSourceInfo | Source root/Files and exact SDK/release identity, independent of executable capabilities |
| EspIdfToolsetInfo | Compiler/CMake/Ninja Files, complete tool inputs, host/export environment and target contract |
| EspIdfImportInfo | CMake anchor, catalog/upstream identity and complete source Files |
| EspIdfProjectInfo | Action-free project, native name/version or imported CMake inputs, declarations and logical directory |
| EspIdfComponentCatalogInfo | Root manifests, candidates, complete Files and SDK/runtime provenance |
| EspIdfDeclarationInfo | Component/resource graph, manifests and imports |
| EspIdfConfigInfo | SDK/chip, project inputs, declarations, opaque model with resolved project metadata, support and native publication tree |
| EspIdfCompilationInfo | Per-image compile-plan/generated/object/archive trees and index |
| EspIdfImageInfo | BIN/ELF/map and model-bound size policy |
| EspIdfPartitionTableInfo | Configuration, native table BIN and source/layout descriptor |
| EspIdfPartitionInfo | Original BIN/ELF/map Files, selected partition/layout, proof and publication name |
| EspIdfPackageInfo | Complete Files/manifest and SDK/Python provenance, without operator capability |

Flash capability/runtime providers are private implementation details of the SDK
facade and module command; they are not exported by providers.bzl.

Providers carry data/File handles during analysis. Canonical UTF-8 JSON and logical
root tokens belong at execution process/artifact boundaries, not an analysis-time
JSON handoff chain. Recursively sorted dictionary keys preserve list order, Unicode
and content-derived settings/member identities. Configuration support and archive
indexes must be relocatable between action sandboxes. Whole models remain planning
inputs; link and image conversion consume their own canonical recipes. Per-unit
compiler recipes exclude unrelated model fields. See [serialization](../adr/0003-sdk-metadata-import.md#canonical-serialization),
[static linking](../adr/0004-ordinary-cc-dependencies.md#static-linking) and
[target payloads](../adr/0011-execution-tool-cache-boundaries.md#target-payload-fingerprint).

## Cache Boundaries And Validation

| Change | Expected work and limits |
|---|---|
| Native source contents | Source indexing; equal directives/membership retain planners. Opted-in Linux C/C++ probes dependencies/configuration first; affected objects/archives follow actual output bytes. No configure from bodies alone. |
| Native source membership/copts | Add/remove units or change owning recipes without renaming unrelated objects |
| SDK/import source body | May rerun CMake/planning; unchanged projected recipes/inputs preserve unrelated objects |
| Inactive branch File | Source indexing; unchanged directives retain planning, no inactive compiler/archive actions |
| Native producer recipe/data | Its connected generator closure and downstream consumers; unrelated recipes stay separate |
| Model/configuration tree | Planning/indexing inputs; compilation/link consume actual required configuration Files, image conversion consumes its argument recipe |
| Selected runtime/tools | Complete selected role inputs remain; compiler/archive omit configure adapters and CMake/Ninja, retain full SDK Python packages and compiler/extra tools |
| Owned link option/fragment | Affects linking; does not itself belong to unrelated compile recipes |
| Application partition CSV | Owning Configure/layout, checks/packages and changed projected stages; not the independent facade bootloader Configure |
| Separately declared embedded resource | Its assembly producer, consuming compiler units and downstream artifacts; conservative include scopes can also retain payload Files. SDK-backed resources remain SDK configure inputs. |
| Native linker fragment | Linking and downstream artifacts; fragment contents are not Configure inputs. |
| Effective sdkconfig.h | Complete consuming compiler inputs; a changed header can invalidate every consuming translation unit, including changes to unused definitions. |
| Project version or second image | Project metadata affects its consuming configs and actual settings/headers; different image owners have separate output trees |
| Partition selector/package output_dir | Validation/publication changes preserve upstream image actions when their inputs remain equal |
| Unselected-host inventory | No re-extraction of equal selected archives or renaming equal target compatibility |
| Operator-only implementation | No image action input or physical extraction invalidation |

There is one `EspIdfCompile` action per active translation unit and one
`EspIdfArchive` action per component archive. Bazel controls their parallelism;
there is no internal compiler threadpool or persistent private subcache. CMake,
source generation, planning, linking, conversion, checking and packaging have
separate action boundaries. Compiler/archive templates expand after planning,
without loading generated BUILD files or creating target labels. The tested
Bazel >=9.0.2 baseline provides the experimental map_directory API; compatibility
and execution behavior are checked with synthetic and real consumers.

Plan trees contain compile/archive recipe JSON plus directory-entry bindings for
sources, shared header sets and ordered archive membership, plus per-unit/archive
GNU response files. Starlark callbacks inspect File entries, not JSON contents.
Starlark binds selected GCC/G++/ar Files from the complete declared toolset. The
small process entry validates the selected SDK runtime on every worker invocation
and launches the driver; it does not import CMake, graph or source parsers. Version
and wheel checks share requirement parsing and distribution lookups within that
process, without caching validation across workers. Complete custom toolsets can
retain the JSON-only protocol, including plans without response Files and opaque
driver trees. Only module-owned runtimes with the private response capability
select the fast path; existing public runtime labels and the legacy JSON protocol remain available.

Compile progress names the actual source File owner. Generated tree children name
the producing label and relative path; expansion creates no source target labels.
Recipe paths and logical root tokens are internal relocation identities, separate
from these labels. `/IDF` and `/IDF_BUILD` compiler prefix maps preserve deterministic
debug paths and resulting image behavior.

Compilers use original sources with complete bounded source/header/configuration
inputs. There is no separate compiler-probing stage or image opt-in: fewer compiler
starts did not establish a wall-time advantage over its preprocessing/filesystem
costs. Effective `sdkconfig.h` changes can therefore rebuild every consuming unit.
SDK/native indexing, stable planning and link/image projections apply automatically.
[ADR 0016](../adr/0016-canonical-build-projections.md) describes the boundaries and
remaining limits. Opaque compiler specs/responses/plugins retain complete native
link inputs; no SDK-version or content-hash allowlist enables pruning.

`EspIdfSdkSourceIndex` caches complete SDK/import metadata independently of
configuration and native bodies. The closed `EspIdfSourceIndex` combines it with
native/configuration/generated metadata for CompilePlan; it never rereads SDK
bodies through that projection. Body-only edits rerun source indexing, preserving CompilePlan and
GeneratorPlan when the index bytes remain equal. Input-set markers
are factored so a distinct File is emitted once while each compiler retains the
same union. Original bytes remain inputs to the actions that consume them.
`EspIdfLinkPlan` projects native inputs and a thin recipe, falling back to all
native Files for opaque options/scripts. SDK/import/configuration inputs remain
complete. ELF/map tree children are published as the existing regular Files.
Image conversion reads only its own arguments and ELF.

Bazel controls compiler concurrency through `--jobs` and available local/remote
resources, using its normal action resource estimates. Rules do not reserve custom
compile/archive/plan CPU or memory amounts and do not impose hard process limits.
The backend runs one compiler per expanded action. The archive template expands
after the object tree completes. The separate templates preserve their existing
mnemonics under the pinned API, which has no per-child mnemonic override. Late
CMake/Kconfig selection and shared inventory indexing keep planning in one action;
there is no analysis-time source discovery or extra planning worker pool. Scheduling,
complete-tool input checking, sandbox creation and Python startup remain real costs; reducing metadata
work does not eliminate those per-unit costs. First-build throughput, unchanged
builds, source edits and cache replay are measured separately.

`EspIdfCompilationInfo` exposes opaque artifact handles for tooling. Images
also provide `esp_idf_compile_plan`, `esp_idf_objects` and `esp_idf_archives` output
groups, allowing inspection/build of those stages without requesting ELF linkage:

```sh
bazel build //:application --output_groups=esp_idf_compile_plan
bazel build //:application --output_groups=esp_idf_objects
bazel build //:application --output_groups=esp_idf_archives
```

Bazel 9.3.1 aquery omits these templates and their expanded children.
Use execution logs/profiles for actual compiler arguments, File inputs and cache
hits. Distinct image owners do not automatically share object paths or links.
See the [cache reference](esp-idf-cache-audit.md) for complete costs and evidence.

## Cache Validation

Run the small/repository suites in [Testing](../testing.md), then relevant explicit
real-SDK tests. Graph probes describe inputs and reachability; aquery action keys omit
input contents and are not measured hits. Use execution logs/profiles and SHA-256
outputs for baseline, unchanged, source edit, source return and clean disk replay.
A native source change must compile only that source for each of the two affected
fixture configurations, without CMake; return/replay must restore byte-identical
image and positive hits for individual object/archive actions.
Report launcher preparation separately. A local disk result proves no remote transport.

## Multi-Chip And Multi-SDK Analysis

Prepare isolated consumers with SDK-supplied chips:

```sh
PYTHONPATH=. python3 -m tests.support.multi_chip_check --work-dir /tmp/idf-chips --output-base /tmp/idf-chips-output --version 6.1-beta1 --chips esp32s3 esp32c6 esp32p4
PYTHONPATH=. python3 -m tests.support.multi_sdk_check --work-dir /tmp/idf-sdks --output-base /tmp/idf-sdks-output --check-isolation --check-mismatches
```

These inspect source/runtime identity, ordinary declarations, application and imported project images,
conversion/check/package and flash analysis. They do not compile foreign binaries or
measure execution-cache hits. Chip/libc round trips need equal raw definitions/inputs
and retained cache outputs before reuse is claimed. Actual host/worker builds and
hardware acceptance remain independent.

## Distributable Rules Layout

Public entry points live under esp_idf; implementation under esp_idf/private. Source
releases, Stardoc, registry preparation, tests/fixtures/examples and CI belong to this
module, independent of an embedding checkout. Python initialization belongs to
the rules module. See [layout](repository-structure.md),
[consumer setup](../migration.md) and [contributing](../../CONTRIBUTING.md).
Generated locks, reports, runtime installations and archives stay untracked.

## CMake Build-System Selection

v1/v2 is explicit per BUILD configuration. Both use File API codemodel-v2 and the
same backend; source membership/configuration/flags need not match between modes.
Switching SDK/build system therefore promises neither identical bytes nor hits.
Older Python/GCC/config/image capabilities are adapted from observed SDK/tool APIs,
not a guessed SDK minor cutoff. Unsupported entries/generators/probes fail, without
another adapter or relaxed constraints as fallback.

The complete declared catalog supplies compile semantics. Public/private/common and
additional strong target links select actual SDK work. Optional relationships do
not select extra archives/options, even if their headers/integration sources are
available to selected components. Applications using such integration must declare
its dependencies. Binary equivalence with every independently trimmed upstream
CMake project is not promised. The bootloader uses its native restricted catalog,
not an unfiltered application graph.

Each release/chip/host/lifecycle needs its own build evidence. The
[adapter decision](../adr/0015-cmake-build-system-adapters.md) and
[test matrix](../testing.md#cmake-v1v2-compatibility-matrix) distinguish parsing,
analysis, actual builds, cache replay and hardware limits.

## SDK Source Facades And Release Selection

SDK component facades derive direct native manifest declarations and their files
from the declared SDK source snapshot. They do not enumerate a refreshing local
SDK view. Invalid SDK selections fail and can recover after corrected inputs;
new inventory members participate in the declared source identity. The pinned
release catalog includes ESP-IDF 6.1.1 with the selected 6.1 series constraints.
Release selection does not imply executed native qualification for every chip.

### Explicit Signed Artifacts

`esp_idf_image(signing_keys = [...])` signs its converted BIN using the SDK-selected
scheme; `esp_idf_partition(src = ..., signing_keys = [...])` signs a regular data
File using the key binding's explicit version. Image DefaultInfo contains the
original ELF/map and selected verified BIN; data placement DefaultInfo remains its
validation. `esp_idf_binary` selects the verified BIN alone, and
`esp_idf_signature_evidence` exposes public keys/evidence. `esp_idf_elf` stops
before signing. Both interfaces require `esp_idf_signing_key` targets. Example
declarations:

```starlark
esp_idf_image(name = "image", config = ":configuration", chip = "esp32c5",
              signing_keys = ["//keys:release_key"])
esp_idf_partition(name = "storage_partition", src = "storage.bin",
                  layout = ":image", partition = "storage",
                  signing_keys = ["//keys:release_key"])
esp_idf_partition(name = "storage_backup", src = ":storage_partition",
                  layout = ":image", partition = "backup")
```

The key label is an explicitly provisioned File outside version control; the rules
do not discover or generate release keys. Only sign actions receive private keys.
An independent SDK verification action publishes the final bytes and public evidence.
Security tools use a separate worker-selected runtime with the complete existing
SDK Python snapshot, without entering compiler/generator closures. Schemes are
SDK-selected for images and explicit for data. `skip_padding` is available only
for SDK V2 data signatures. RAM, double signing and applying a V1 app signature to
a V1 bootloader fail. SDK-randomized signatures have no fresh-build byte-identity
promise; unchanged/cached artifacts retain ordinary Bazel reuse.

For native SDK signing profiles, declare `esp_idf_signing_key(sdk, key, version,
logical_name)` and pass that target as `esp_idf_config(signing_key = ...)` and
`esp_idf_image(signing_keys = [...])`. The logical name must match native key selection.
Configure binds only that metadata and any V1-required public verification File;
it never reads private key contents. Native sign commands are interpreted as
explicit downstream requirements, not executed by the generic producer executor.
SDK signed-only size checks remain bound to the selected image through its actual
signature edge. The image owns unsigned conversion and separate signing and
verification actions; only the verified selected BIN enters publication. Profiles with automatic SDK signing disabled also remain
supported when signing uses an explicitly declared local private key File.
Private keys do not belong in project CMake resources. In the manual V1 profile,
`SECURE_BOOT_VERIFICATION_KEY` selects a public resource: declare the binding
target in the app project's `cmake_inputs` and use its logical output path, such
as `release_key/public_key.bin`. The SDK-resolved app verification resource must
select that binding's derived public File; a missing binding or different resource
is rejected. An independent SDK bootloader receives that
binding's public File through the native inherited CMake variable. No parent
application build or private Configure input is introduced. See
[ADR 0018](../adr/0018-signed-artifact-boundaries.md).

#### Ordered local signers and package trust

`signing_keys` is ordered. V2 images and data can declare multiple local keys;
V1 app/table signatures and symmetric bootloader envelopes accept one. Each
additional signer appends through the SDK to the preceding owned intermediate.
Its action receives only that signer's private File, the previous bytes and the
compact recipe. One final verification checks every required public key, exact
signature count, unique signers and original payload/padding preservation.
Multi-key `skip_padding` is rejected. Capacity comes from the resolved chip's
`SOC_EFUSE_SECURE_BOOT_KEY_DIGESTS` and the selected SDK signature-sector format,
so a chip with one slot cannot inherit another chip's three-slot capacity.

`esp_idf_package(trusted_signing_keys = [...])` declares acceptable executable
and signed-table roots using separately extracted public Files. Every required
artifact signature must belong to that set and satisfy the resolved native
scheme/capacity. With no explicit trust set, executable keys must still agree.
Independent ordinary data keys do not join executable trust. This proves host
publication consistency, not eFuse provisioning, revocation or hardware boot.

For several signing variants of one compile/conversion owner, declare an unsigned
`esp_idf_image(config = ..., chip = ...)`, then select it through
`esp_idf_image(base = ":unsigned_image", chip = ..., signing_keys = [...])`.
Exactly one of `config` and `base` is allowed. A base must be an unsigned typed
image and a variant must request signing; SDK/chip/native-primary-key checks
remain in force. A variant forwards the original ELF/map and compilation/layout
providers, registering only its own security stages. It introduces no second
compile, archive, link or conversion owner. Separate config-based image targets
remain separate owners, even if they happen to select identical keys.

#### Local keys and excluded external signing

External signing **will not be implemented**. This includes HSM/PKCS#11, remote
signing services and importing independently signed outputs as verified typed
artifacts. HSM keys are excluded even when the device is locally attached: these
interfaces require a private key File, not a key handle. The selected Bazel worker
receives that explicitly declared File under the normal execution/input contract.
The SDK configuration term "external signing" can instead mean disabling native
automatic signing; local-key signing through the rules remains supported in that
configuration. See the [scope decision](../adr/0018-signed-artifact-boundaries.md#local-key-files-and-signing-scope).

<a id="native-secure-boot-v1-profile-limit"></a>

#### Native Secure Boot V1 table workflow

The configuration owns the unsigned semantic table and independently signed,
SDK-verified deployment bytes. The recognized native ECDSA table producer binds
its exact source, output, version and logical key; it does not execute through
the generic generator. `esp_idf_package` selects verified deployment bytes while
placement/layout checks retain the unsigned descriptor/hash. Final table size and
its signature source/SDK/chip/key evidence are rechecked before publication.

`SECURE_SIGNED_APPS_ECDSA_SCHEME` requires the V1 table signature even when
`SECURE_BOOT_BUILD_SIGNED_BINARIES` disables native automatic signing. Bind the
local key with `esp_idf_config(signing_key = ...)` and select image signing
explicitly. A missing required table signature is an error, not an unsigned
publication alternative. `esp_idf_partition_table` requests semantic layout only;
`esp_idf_deployment_partition_table` requests the selected deployment File, with
no firmware compilation. The configuration's signature-evidence group exposes
the table's public proof. These outputs do not enter configuration/compile inputs.

The BUILD-resolved policy routes the private-key signing template. If this V1
binding does not select ECDSA table signing, no sign child is created and the
finalizer copies only the raw semantic File. The unsigned branch never reads
physical children left from an earlier signed selection. A key File is an
expansion capability, not an input of an unsigned productive spawn. Automatic
and manual ECDSA policy both select signing; the unsigned output group remains
independent of either branch.

The [native application/table qualification](../testing.md#native-v1-application-and-signed-table)
covers SDK 6.1 / ESP32 / v1 reflashable publication and edit/return/replay. One-time
provisioning is a separate workflow; other selections need their own evidence.

An independently requested reflashable V1 bootloader can use
`esp_idf_image(signing_keys = [...])` without demanding that application/table branch. Its
[native qualification](../testing.md#independent-native-v1-bootloader)
uses SDK 6.1 / ESP32 / v1 and explicit reserved boot geometry. Its SDK-required
public key is a real configuration/compilation dependency, so rotating that key
can rebuild the affected bootloader unit. This is separate from V2 private-key-only
downstream signing isolation.


Manual reflashable V1 metadata also checks that a derived hardware-key File
already exists. Configure projects only that existence fact from the explicit
V1 binding and SDK-resolved encoding into an empty scratch sentinel, then removes
it before snapshot capture. No derived secret is produced or exposed there.
The artifact importer accepts that exact SDK-resolved derived path only with
the declared V1 signing binding; another path still fails as undeclared. Manual
SDK mode need not emit a `digest-private-key` producer in its metadata snapshot.
The downstream signing action derives its actual key in separate temporary
scratch and never consumes the metadata sentinel.

The selected SDK's `components/partition_table/CMakeLists.txt` conditions its
automatic signing command on `SECURE_BOOT_BUILD_SIGNED_BINARIES` and
`SECURE_SIGNED_APPS_ECDSA_SCHEME`. The explicit downstream security owner preserves
that binding while keeping private keys out of generic producers; disabling the
automatic command does not remove a required deployment signature.

Private-key bytes reach signing and public-key extraction. Verification consumes
the signed bytes and public File independently; Configure receives logical/version
metadata and the required V1 public File. These input edges explain why key-byte
changes need not enter native configuration.

```mermaid
flowchart LR
  I["Original image or explicit data File"] --> S["SDK signing"]
  K["Declared private key"] --> S
  K --> E["Extract public verification File"]
  E --> V["SDK verification"]
  S --> V
  V --> P["Verified BIN and public evidence"]
  M["Logical key/version and V1 public File when required"] --> C["Native Configure"]
```

## Secure Boot V1 One-Time Bootstrap And Updates

The ESP32 native one-time profile uses declared defaults selecting
`SECURE_BOOT_V1_ENABLED` and `SECURE_BOOTLOADER_ONE_TIME_FLASH`. Its bootstrap
bootloader remains the raw native image: do not give that image `signing_keys`
and do not use a reflashable digest envelope. The application and deployment
table retain their required V1 signatures and matching public trust. Every
executable in the package must select the same one-time profile. The raw
bootloader's explicit native public-key binding must match app/table trust;
missing or different embedded-verification-key bindings fail publication. This
requires no bootloader signature and adds no private File to packaging.

Declare `esp_idf_package(purpose = "secure_boot_v1_bootstrap", ...)` with exactly
one raw bootstrap bootloader and at least one signed app. The normal
`purpose = "deployment"` rejects this profile. Subsequent publication uses
`purpose = "secure_boot_v1_update"`; that purpose rejects any bootloader
replacement. An update can select a signed app or explicit data placements.
Both purposes preserve ordinary layout, signature, size, native auxiliary and
trust checks. The manifest adds public workflow selection and hashes of every
flash File. It contains no device identity, device key or private-key digest.

The SDK-owned local operator is `@sdk//tools:provision-v1`. Its build prepares
runfiles; execution is an explicit device operation. Ordinary `tools:flash` and
`tools:encrypted-flash` reject bootstrap packages. An operator who deliberately
wants first-boot provisioning invokes, from their consumer workspace:

```sh
bazel build //:bootstrap_package
bazel run @sdk//tools:provision-v1 -- \
  --package-dir=bazel-bin/bootstrap_package --port=/dev/ttyUSB0 \
  --confirm-one-time-provisioning
```

The bootstrap runtime confirmation is checked before SDK runtime/device access.
Package directory and port are runtime arguments, not Bazel buildsettings. The
command builds no package: it consumes the selected package directory, checks
its declared SDK/release/Python provenance against this SDK operator binding,
validates every flash File hash, then reads the
SDK's ESP32 eFuse fields. Bootstrap requires no enabled secure-boot version,
unused flash-encryption state, a writable secure-boot enable field, a supported
coding scheme and an unused, readable, writable secure-boot key block. When
first-boot encryption is also selected, its key block must likewise be unused.
A read-protected zero is never accepted as an empty block. The checked SDK serial
connection remains open through flashing; the operator does not reopen the port
between checking state and writing. No host command burns an eFuse or derives
this device's bootstrap secret. The selected native bootloader performs its
one-time first-boot provisioning, which changes device security state irreversibly.

Updates select their built update-purpose directory with the same operator's
`--package-dir` and `--port` runtime arguments; no bootstrap confirmation is
needed. Ordinary `tools:flash` also accepts checked update packages through
its existing settings. Both paths require V1 already enabled and V2 disabled.
This preflight establishes the workflow state, not the identity of the installed app verification key. On-device
trust and acceptance remain SDK/device concerns. The command does not offer
bootloader recovery, eFuse reset, external signing or a generic eFuse API.

The separation matters because cached host artifacts can be reused across
devices, while one-time state belongs to one explicit operator invocation:

```mermaid
flowchart TD
  C["Declared native V1 one-time configs and local app/table key"] --> B["Raw bootstrap bootloader + verified app/table"]
  B --> P["Checked bootstrap package and public File hashes"]
  P --> O["Local provision-v1: runtime package path/port; bootstrap confirmation"]
  O --> F["Validate hashes and SDK eFuse preflight"]
  F --> W["Flash using the same checked serial connection"]
  W --> D["Native first boot: device-owned secret, digest and irreversible enable state"]
  U["Checked update package without bootloader replacement"] --> V["Local flash: require already enabled V1"]
  D --> V
```

Port, confirmation, device state and operator runtime stay outside all image,
signing, table and package actions. Building this target prepares only its SDK-local runtime; it does not build
firmware, authorize hardware access or perform it. Host/virtual-SDK checks and hardware qualification are
recorded separately in the [security evidence](../testing.md).

## Flash Encryption

Select the SDK flash-encryption policy in each image configuration's declared
defaults. Packages contain checked plaintext, public encryption selection and
region bounds. No device key enters a build action. An ordinary flash can prepare
the SDK's first-boot encryption flow; device state is an explicit operator concern.

```sh
# Development-mode download encryption on the explicitly selected device.
bazel run @sdk//tools:encrypted-flash \
  --@rules_esp_idf//tools:package=//:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0

# Offline encryption, without hardware access. Output must be a new directory.
bazel run @sdk//tools:encrypt \
  --@rules_esp_idf//tools:package=//:package -- \
  --key /operator/flash.key --output /operator/deployment
```

The offline command uses SDK espsecure with the selected eFuse encoding, checks
ciphertext padding against placement limits and leaves explicitly plain regions
unchanged. Its output manifest identifies ciphertext; it contains no key hash,
key path or device identity. Key-manager provisioning has no offline adapter.

## Independent ESP-TEE

A supporting SDK exports `@sdk//:tee`. Declare the application's config with
`tee_mode = "application"`. Declare the secure image's own config using
`project = "@sdk//:tee"`, `build_system = "v1"`, `tee_mode = "secure"` and an
explicit `tee_partition_table` File. A public filegroup on the app config's
`esp_idf_partition_table` output group supplies that File without compiling the
app. Each config selects its own defaults, explicit `tee_deps` native/catalog
requirements and optional `tee_services` component imports plus
`tee_service_yaml` Files. App and TEE receive the same declared
service interface inputs, with independent native generated snapshots.

The forward table File connects application and secure configuration without an
application-compilation prerequisite. Their compilation branches meet later at
checked placement and packaging; arrows carry File dependencies between the
independent owners.

```mermaid
flowchart TD
  Y["Shared declared YAML/public headers"] --> A["App config with own defaults"]
  Y --> C["TEE config with own defaults and services"]
  A --> T["Native partition table File"]
  T --> C
  A --> AI["Application image pipeline"]
  C --> TI["TEE image pipeline"]
  B["Independent bootloader config/image"] --> P["Typed compatible placements and explicit package"]
  AI --> P
  TI --> P
```

For a local service whose CMake branch exposes only headers to the application,
declare separate `esp_idf_import_component` targets for its application interface
and secure implementation. They use the same `component_name` and CMake entry;
only the secure import needs the implementation source Files. Pass the respective
target in each config's `tee_services`. Keep shared headers/YAML in both declared
inventories. An implementation File explicitly declared in an application's
exported include scope remains a possible textual input of conservative compiler
and linker fallbacks; it cannot safely be discarded by filename extension.
Export a public header directory such as the SDK example's `include/`, keeping
implementation directories outside that interface in both configurations.

Build the secure image with `esp_idf_image`; place it with
`esp_idf_partition(image = ":tee_image", layout = ":app_image", partition = "tee_0")`.
Use the actual CSV partition name: the single-app SDK table names its TEE slot
`tee`; the OTA table uses `tee_0`/`tee_1`. TEE slots require a typed native TEE
policy and the exact table used at Configure.
Select `esp_idf_image(signing_keys = [...])` for Secure Boot/OTA policy, then
request `esp_idf_binary` for a standalone OTA BIN or use an explicit checked partition. Native TEE
initialization data remains a separate demanded producer. See the independent
[tee_basic example](../../examples/esp-idf/security/tee/tee_basic/README.md).

For SDKs whose TEE main declares managed dependencies, select that SDK manifest
with the public component-manager extension in MODULE and pass the resulting
`@tee_components//:components` in `tee_deps`. The SDK source facade does not
acquire or infer these dependencies during Configure.
