# ADR 0015: CMake v1/v2 Projects And Offline Manifest Resolution

## Status

Accepted. ESP-IDF CMake v1 and v2 share one BUILD-owned configuration/image
pipeline. GNU Make is outside this contract. Source provisioning, Python policy,
worker/operator isolation and action-cache boundaries follow ADRs 0001–0014.

## Selection And Ownership

Every `esp_idf_config` explicitly selects `build_system = "v1"`
or `"v2"`, including a derived bootloader. Omission, `auto`, unavailable SDK entry
points and configure errors do not select another lifecycle. Inspect the resulting
model's `build_system` field for the selected adapter. Entry availability establishes
neither support for every generator/probe nor a successful image build.

An imported project's SDK entry points must match its explicit build-system
selection. Base and child may choose different lifecycles with the same SDK/chip.
ESP-IDF 6.0's original bootloader project uses v1: declare its configuration with
`build_system = "v1"` even when its application configuration uses v2. This is an explicit
BUILD selection, without rewriting the project or substituting an adapter.

Reviewed 5.x/6.x catalog entries and paired local SDK/constraints labels use the same
pipeline. Release/chip/host combinations need independent compatibility evidence.
The module internally provisions SDK-compatible interpreters, live constrained
packages and shared import/action runtimes through public Python APIs. Consumers
select SDKs and execution hosts; no Python initialization is required.

## Shared Configuration And Image Pipeline

Lifecycle adapters normalize their version-specific upstream metadata. A scratch
harness materializes explicit roots, probe sources, Kconfig and actual partitions,
then renders complete programs from an immutable plain-data context. File API/Ninja
projections, ordered archives/link ownership, canonical serialization, configuration
artifacts and execution backend have one owner.

CMake and assembly programs are declared Jinja2 templates. Python supplies plain,
validated data, ordered component/version lists and explicitly selected backend
capabilities. Templates own source syntax, presentation loops and optional blocks;
CMake retains control flow that executes during configuration. No pre-rendered CMake
fragments or callbacks enter the template context. Whole-document templates cover
catalog, imported-project hooks/metadata, components, manifest requirements, link
capture and toolchain;
symmetric `cmake/v1/backend.cmake.j2` and `cmake/v2/backend.cmake.j2` macro modules
encapsulate lifecycle differences. Shared blocks are extracted only when they have
one coherent reused responsibility. Names use `snake_case` plus the output language
extension and `.j2`; version is a directory dimension. Generated output paths and
CMake include/defer boundaries remain stable.

The renderer uses `StrictUndefined`, explicit CMake quoting, UTF-8, LF and retained
final newlines. HTML autoescaping is disabled for CMake/assembly. Its environment
and loaded templates live only for one operation, with no persistent bytecode or
rendered-output cache. Templates read no SDK/filesystem state and perform no discovery.
All template imports/includes are packaged module sources. Jinja2 and MarkupSafe
belong to the selected constrained generator runtime, with the same hash-locked,
SDK-owned platform-aware package provisioning. They do not become
resolver bootstrap or repository-only inspector dependencies.
Completed File API and Ninja metadata share a single snapshot. Declared inventories and textual
projections share the same private input adapter across both lifecycles; their
canonical model, hashing and public provider contracts are identical. CMake's File API
`codemodel-v2` is independent of the ESP-IDF build-system version.

CMake runs inside the configuration action with `block-network`; generated and
explicit imported projects have the same restriction. Preliminary Kconfig and CMake
disable SDK component acquisition, new-version checks and automatic Git submodule
initialization. CMake sets these controls after tool exports; manifest environments
cannot replace them. SDK/component sources must already be complete. Missing inputs
fail without modifying shared SDK extractions, fetching, or falling back to another
lifecycle. Imported FetchContent/file(DOWNLOAD)/child-download behavior violates the
same input contract. Ninja supplies metadata for the image pipeline and never
executes it. Sandbox enforcement and infrastructure transport have the distinct
boundaries defined in ADRs 0001 and 0010.
Plan-driven per-unit/per-archive actions invoke the selected compiler/archiver;
linking directly invokes supported preprocessing/ldgen recipes and the linker.
Imported and generated projects use the same component/interface/ordinary library and artifact contracts.
Unknown native producers remain errors; there is no fallback CMake/Ninja build.

### Classic CMake Lifecycle

v1 project.cmake performs discovery and early requirement expansion. Its description
supplies public/private and managed requirements. Where the SDK lacks its exporter,
a configure-only adapter reads component properties/common requirements and normalizes
them to the shared schema. Empty CMake list exports become empty lists, not empty
component names. Detect metadata capabilities rather than guessing minor cutoffs.

Declared local manifests use the selected snapshot's upstream parser before
requirement expansion. The adapter supplies already-declared roots and disables the
registry solver/download phase. It never edits SDK source or fabricates dependency
locks. The early requirement hook is an internal SDK protocol; changes require an
explicit adapter update and real integration evidence.

### CMake v2 Lifecycle

v2 suppresses only the registry-download hook while retaining SDK initialization,
manifest injection and Kconfig. Some SDK entry points enter that loop despite a
disabled manager; the hook must not demand a nonexistent downloader result.
Unexpected hook arguments or an enabled downloader fail.

For manager interfaces before protocol 5, declared manifests use the common upstream
interpreter/namespace context. All discovered SDK/import names supply lookup context,
but only declared manifest roots are evaluated. Newer native manifest protocols
remain upstream-owned. Component inclusion completes before executable setup;
deferred hooks only export metadata and cannot add component subdirectories late.

The important ordering difference is where requirements become active. These
paths compare the lifecycle ordering just described; both publish the same model
schema, but neither path may add components during deferred export. The v2
downloader guard rejects unexpected/enabled acquisition rather than running it.

```mermaid
flowchart LR
  subgraph V1["Classic lifecycle"]
    D["project.cmake discovery"] --> M["Declared manifests: upstream parser"]
    M --> R["Early requirement expansion"]
    R --> C["Native configuration"]
    C --> E["Metadata export or property adapter"]
  end
  subgraph V2["v2 lifecycle; downloader disabled"]
    I["SDK initialization"] --> N["Native/declared manifest injection"]
    N --> K["Kconfig and component inclusion"]
    K --> X["Executable setup"]
    X --> F["Deferred metadata export only"]
  end
  E --> S["Shared canonical snapshot schema"]
  F --> S
```

### Kconfig Convergence

Resolve declared defaults, project Kconfig and available component Kconfig before
validating active manifest conditions. Conditions may depend on the generated
sdkconfig.json. Reconfiguration uses that actual context, checks root/transitive
conditions and versions again, and is bounded to eight passes. Within the action,
parsed manifests are reused but conditions are evaluated against each actual
configuration. Adjacent equal signatures establish a fixed point; a repeated
non-adjacent signature is a cycle. Unknown symbols, cycles, non-convergence and
inconsistent final requirements fail explicitly. Complete final Kconfig digest
validation remains mandatory; local memoization never substitutes for it.

A bootstrap configure may be retried only when it produced a complete resolved
configuration needed by manifest interpretation. An unrelated final configure error
remains fatal. The final model and generated configuration must agree on the complete
resolved Kconfig digest. This can add work inside a configure action; it is not a
second image build or a source-selection bootstrap command for users.

The convergence loop is bounded within one configuration action over declared
catalogs. Adjacent equal signatures allow final digest validation; a cycle,
exhausted budget or unrelated configure error ends in failure. Arrows are
iterations and outcomes, not additional image builds.

```mermaid
flowchart TD
  I["Independent initial SDKCONFIG"] --> C["Configure selected backend"]
  C --> R["Resolved Kconfig and active requirements"]
  R --> D{"Compare selection signatures"}
  D -->|"adjacent equal signatures"| V["Validate complete final Kconfig digest"]
  V -->|"model and configuration agree"| M["Final model/support"]
  V -->|"mismatch"| X["Fail explicitly"]
  D -->|"changed; pass budget remains"| C
  D -->|"cycle or exhausted budget"| X
  R -->|"missing active source or invalid requirements"| X
  C -->|"unrelated final configure error"| X
```

## Manifest Source Catalogs And Offline Resolution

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
    runtime = "@image_runtime//:runtime.json",
    provided_dependencies = {"vendor/driver": "//app/overlays/driver:idf_component.yml"},
)
use_repo(components, "managed_components")
```

| Attribute | Contract |
|---|---|
| name | Generated source catalog repository name. |
| manifest | One original YAML label per public repository. Its technical root identity derives from the declared label; native components bind their names in BUILD. |
| provided_dependencies | Source-resolved identities, with optional namespace, mapped to original manifest anchors. |
| download_dependencies | True by default; permits acquisition of missing external candidates. |
| sdk, runtime | Matching SDK and validated local Python snapshot descriptors. |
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
Explicit non-secret manifest parameters travel with the catalog into offline
configuration; conflicting catalog environments are rejected.

BUILD consumes the repository's component references directly:

```starlark
load("@rules_esp_idf//esp_idf:defs.bzl", "esp_idf_component")
esp_idf_component(
    name = "main",
    srcs = ["main.c"],
    deps = ["@managed_components//:components"],
)
```

The aggregate and identity-specific references carry the original root manifest
context and source catalog; they never compile that local root a second time.
The active BUILD graph determines solver roots and merges their catalogs offline.
The source catalog carries typed root Files directly, without a manifest BUILD
rule or generated helper target. Discovery happens in the repository phase;
active root/version/condition solving remains a BUILD Configure operation.
Configuration uses the SDK's solver exclusively against
catalog Files, SDK builtins and explicit imports. It evaluates conditions, target
support, overrides, versions and public/private requirements offline. Missing
candidates and version conflicts fail before compilation, without network fallback.
`require: no` supplies an available source without a native compile/link edge.
A generated manifest cannot authorize an unknown acquisition after analysis.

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

## Strong Graph, Interfaces And Link Ownership

Public/private REQUIRES and common requirements form the declared SDK graph. Direct
CMake target-link calls can add strong link obligations outside those fields.
File API backtraces distinguish them from optional-requires calls; independent
literal-call records preserve a later strong link when File API coalesces the same
pair after an optional call. Keep these link edges distinct from public/private
compile interfaces, which come from actual CMake probes.

Object-order phony aliases can reference directories already created by CMake in
the build tree. These directories order no generated File and contribute no
generator recipe. Recognition is limited to phony traversal and resolved build-tree
directories bound by compiler `OBJECT_DIR` metadata to actual object outputs;
a missing/unrelated path or a direct generator File dependency remains an error.
Directory recognition is contextual and must not populate a cache that could
authorize the same path as a later direct File input.

Only the active strong closure contributes archives, vendor libraries, owned link
options, fragments and ldgen libraries. Optional catalog relationships alone do not
select archives. Direct target_link_options exports cover flags lacking backtraces;
preserve SHELL groups, GCC LINKER spelling, all owners of duplicate groups and
unconditional common/global options. Reject ambiguous overlaps and argument-bearing
options without grouping. Transparent command recording must preserve option origins.

Both adapters emit output-keyed preprocess/ldgen recipes. Static templates may feed
ldgen directly; generated preprocessing outputs create explicit template edges.
Static -T scripts remain inputs. Do not dispatch by script count/name or image
role. Missing/duplicate/cyclic producers fail. Scratch metadata never becomes an
undeclared runtime source or configure-sandbox path in the model.

## Bootloader And Generator Capabilities

Import the SDK's actual bootloader subproject through `esp_idf_import_project`
and generic scratch project hooks. No role attribute selects the entry point.
Retain its native main, limited catalog, startup/bootloader defines and configuration
behavior. Native BUILD dependencies extend its selected closure through the same
backend as applications. Only synthetic application probes are removed.

Recognize the exact v1 cmake -E touch producer for CMake's empty executable unit;
other unknown generated sources/headers remain unsupported. Generator environments
preserve IDF_BUILD_V2, including empty v1 values, and complete Kconfig verification.
SDKs without selectable libc identify newlib through their imported runtime graph,
not an invented newer Kconfig symbol.

Image conversion imports actual producer arguments and adapts worker tool capabilities: esptool 4
CLI spelling, native producer capabilities, chip-specific minimum revisions,
ESP32-C2 MMU page mode, or newer full revision/page-size fields. Preserve argument
order and bytes where applicable; do not invent absent fields or SDK-version cutoffs.

Producer command segments carry their actual working directory. A `cd`, including
the Windows `/D` form, may select the build root or a descendant; resolved paths
outside that tree are rejected. Relative ELF/BIN, size-check and metadata operands
resolve from that segment's directory. Ninja's declared outputs remain relative to
the build root, so a stamp helper must still name the exact declared output and
cannot overwrite the selected executable or binary. Directory normalization changes
neither serialized recipes for equivalent producers nor native compiler inputs.

Older SDKs ship confgen.py and Python helpers instead of the installed kconfgen
module. Record that capability and declare those sources where used. Worker actions
execute the selected upstream generator with their matching snapshot. Missing newer
environment keys are not synthesized. Compiler capability checks retain support for
older GCC without requiring newer prefix-map options; complete target flags/specs,
macro redaction and execroot-relative headers remain significant. The low-level
Bazel compiler toolchain omits `-fcanon-prefix-map` for inspected GCC versions
before 13, retaining its file-prefix maps and header-path protections. This
capability rule preserves the same compiler input protections for template-expanded
per-object actions; it is independent from SDK lifecycle selection.

## Explicit Harness Inventory

One harness components tree represents explicit CMake imports, resolved managed
sources and role-specific Kconfig wrappers. A bootloader_components symlink aliases
that tree for original SDK project root selection. Native declarations never come
from scanning an application's conventional components directories. The SDK's
original startup/main, component source priorities and supported override behavior
remain authoritative; finding an available directory does not alone select its
archive. Classic SDK bootloader root enumeration and v2 extra-component promotion
remain exercised separately.

## Catalog Semantics And Limits

Each configure action interprets the complete declared application SDK/import catalog,
or available upstream bootloader catalog. It imports per-component source groups,
settings, public contexts and archive membership. BUILD declarations select among
those results during execution; they do not reconfigure each component with a
trimmed COMPONENTS list. BUILD_COMPONENTS availability alone is not a strong edge.

Selected components may contain optional integration sources/interfaces from catalog
availability without requiring the integration archive. Applications using such an
integration must declare its SDK dependencies. Optional headers actually used remain
real inputs even with an unselected archive. Never invent compiler/link flags to mask
missing requirements or expand an optional edge just because it is available.

This catalog contract does not promise source/settings/binary equivalence with every
upstream minimal-component CMake project. Custom membership-sensitive CMake requires
its own supported contract. Source Files and generated library producers are explicit;
there is no BUILD parsing, duplicated MODULE application graph or execution-generated
Bazel targets. Dynamic selection remains inside predefined actions.

## Cache And Isolation Contract

Build-system/chip selection changes configuration/action inputs, not physical archive
identities or Python resolution policy. Adapter scripts and complete source/tool/
Python and template Files remain declared. Internal session objects do not enter
serialized models; explicit projections retain ordered settings and canonical bytes.
Changing adapters, templates or their input layout can invalidate complete runtime
closures even when model/recipe bytes match. Such upgrade invalidation is distinct
from steady-state source edits and replay. Corrected semantic metadata can legitimately
change model bytes, selected libraries and resulting image; matching model subsets
do not preserve action keys when other inputs/paths change.

Each selected translation unit and component archive has its own Bazel cache entry.
SDK/import bodies can repeat configuration and planning. Native bodies preserve
CMake when declaration/manifest/Kconfig inputs are equal, rerun planning and compile
only units whose projected recipe or inputs change. Broad header candidates remain
legitimate invalidation; inactive branches have no compile/archive actions.
Metadata-only model changes do not automatically invalidate objects. Different
configuration/image labels still own separate trees and can duplicate work.
Full runtime changes can invalidate every action declaring that runtime. Template
expansion, cache service hits and unchanged bytes require independent evidence.

Exact CSV bindings, checked publication, worker-selected runtime/complete compiler
contracts and local operator capability remain independent responsibilities.
Native producers validate regular outputs within their scratch build tree and copy
them into declared Bazel artifact trees. Package consumers accept Bazel's sandbox
symlinks for those declared inputs, retain bounded lexical artifact paths and
revalidate placement, bytes and exact/bounded sizes against the owning table.
Operator-only code must not become an image input; shared esptool vocabulary and
snapshot validation are deliberately shared runtime code. v1/v2 or cross-version
cache hits, action identity and binary equality are not presumed.

## Validation

Test required selection and failure without fallback, strong/public/private/optional
requirements, duplicate optional/strong links, full Kconfig validation, bootloader/
generator shapes, older CLI/config capabilities and release grammar. Repository tests
separate physical reuse from action semantics. Shared unit/analysis fixtures exercise
both normalized formats without claiming every SDK release can build.

Real SDK fixtures cover application/bootloader, extra bootloader sources, ordinary/
generated libraries, manifest conditions, metadata/CSV/publication bindings and actual
cache replay. A declared optional component has deliberately failing source/link
options and must remain in the catalog but outside the selected closure. Factory/OTA
condition changes and private interface isolation require separate assertions.

Keep model bytes, raw action paths/arguments/input DAGs, configured targets, reachable
work, executed hits and output hashes separate. Disk replay proves local reuse, not
remote transport/cross-worker execution. Hardware validation remains separately
authorized. [Testing](../testing.md) records commands, matrix coverage and measured
limits; generated reports remain outside source control.
