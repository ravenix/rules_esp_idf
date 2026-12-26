# ADR 0008: Repository And Action Cache Boundaries

## Status

Accepted. Physical provisioning, live resolution and image actions have separate
identities and invalidation boundaries.

## Declaration Groups And Internal Artifacts

esp_idf_dependency_group contributes graph structure and selected exported interfaces,
without owning compile/archive outputs. Its optional typed kconfig_conditions are
canonical declarations, evaluated against each configuration during Configure and
planning. Empty conditions preserve unconditional grouping. Group labels and full
condition programs never enter member unit/archive identities. Effective ordered
settings and bounded complete File bindings retain their existing cache units.
Condition/topology edits may rerun Configure/planning; only changed member recipes,
File bytes or complete tool/runtime inputs require recompilation. An inactive source
body reruns source indexing; equal lexical/membership records preserve planning
without emitting a unit/archive for that branch. All
candidate declarations remain analyzed, Kconfig roots remain available, and upstream
source acquisition or generated-File preparation can still occur. An independent
active edge may select a member beneath an otherwise false group. The SDK aggregate is resolved against
the selected context's available builtin candidates, independently of physical SDK
materialization. Explicit unavailable SDK requests still fail.

Requests, models, compile plans, indexes and placement proofs are target-owned
internal artifacts. Their paths do not depend on publication output_dir. Moving
metadata or shared adapter sources can invalidate actions once; complete declared
runtime inputs remain necessary. Neither an internal path nor a shared helper is a
separate cache layer. Public flasher_args.json remains a package output.

## Manifest Acquisition And Component Source Views

The components extension enumerates a conservative manifest candidate graph without
chip/defaults/Kconfig selection. Registry metadata and Git references form an observed
snapshot; an explicit refresh discriminator can request an updated graph. This is
separate from Python's per-server live-index policy. Overlays take source precedence
and retain version checking. Different conditional ranges are catalog alternatives;
the SDK solver chooses the active solution offline during configuration.

Registry candidates retain separate upstream tree hashes and full archive-byte
SHA-256 values. Raw archive/Git repositories have immutable specifications and share
materialization independently of source catalog, SDK, defaults, chip or project.
Acquisition staging/metadata inspection is separate work from reusable physical
repositories. A facade or metadata reevaluation may repeat staging; it does not
justify changing an equal raw archive repository specification.

The catalog declaration emits canonical metadata and complete File bindings. Full
source-resolved component identities have stable labels independent of
selected versions. Upstream source normalization supplies the registry default
namespace only for registry sources; Git/local names may stay unqualified. Native
CMake names are a separate resolved mapping, with collisions rejected. Namespace
or source changes can legitimately alter resolution and dependent recipes, while
equal archive/Git payload specifications retain physical reuse. SDK/catalog references
normalize through the same import rule. Adding unselected candidates can repeat configure/planning because those stages consume a
conservative complete inventory. Per-unit compiler actions never take the whole
catalog as a blanket input. Source body edits do not change manifest acquisition;
Kconfig/default/chip changes select among candidates in BUILD. Inactive conditions
can cause early source downloads, but never inactive compiler/archive actions.

Independent example projects explicitly import the existing `<sdk_name>_sources`
repository from the SDK extension. A public `use_repo` alias exposes original
example/default/resource Files without another download, repository view or SDK
extraction. SDK source identity is the selected reviewed release/archive integrity;
example BUILD changes do not change the physical repository specification. The
public export does not add SDK/runtime/configuration inputs for ordinary consumers.
Across independent roots, download and contents reuse still depend on Bazel cache
configuration. Equal declarations do not promise shared configure/compiler actions.
A separately pinned `http_archive` remains supported for independent application
sources; its download and contents-cache tests retain their separate purpose.

Archive/Git acquisition is independent from source exposure. One mechanical inventory
implementation serves SDK exports and source views; label-binding helpers remain
separate from materialization. Views use an explicit original anchor/subdirectory,
so SDK/chip/Python/configuration changes do not create new view identities.
Local file symlinks are materialized per output base; portable repository-contents
reuse of those views is not promised. Immutable acquisitions retain their caches.

Complete original-tree watches and membership inventories belong to repository rules.
They expose sorted Files plus a complete `sources` group, not CMake-selected targets.
Body edits preserve generated BUILD bytes when membership is unchanged. They still
change action input bytes; SDK/import body edits can also rerun configuration.
Inventories do not authorize discovery of new consumer roots.

## Problem And Phase Model

Download reuse alone is insufficient if unrelated facade/catalog/compatibility changes
repeatedly extract large archives. Repository fingerprints include transitive Starlark
loads. Physical implementations must not load image selection or action declarations.

Projects are action-free. Each chip-configured config owns independent Configure
and demand-driven native table/publication actions. Images forward the same layout
handles for shared configs. Source defaults and definitions are explicit; one
config consumes no other config's outputs. Raw image paths follow static target
names; actual imported metadata remains execution data. Placement/package changes
add no compiler/link inputs. BUILD statement order is a readability convention;
commands, paths, tools and input bytes determine reuse. Runtime/protocol/output-
owner changes may invalidate broadly once, independently of steady-state reuse.

Distinguish downloads, extraction, inspection, live Python resolution, stable snapshots,
package/runtime descriptors, configured analysis, CMake actions, compile/link/artifact
caching and operator effects. CMake is execution work; repository setup remains local
provisioning. All productive image subprocesses carry `block-network`; Bazel cache/
execution transport remains available outside their sandboxes. Execution information
participates in Bazel 9.3.1 spawn fingerprints. A policy/environment/adapter change
can therefore invalidate broad action sets even with equal source bytes. This is
separate from steady-state repeated-build/source-edit reuse and must not invalidate
unchanged physical SDK/tool extraction specifications. No cache deletion is required. Native spawn fingerprints and disk/remote cache
lookup digests are separate evidence: a transport cache may reuse deterministic
outputs across execution-policy changes. Isolation controls must disable action
transport caches and require actual execution; a reused result proves no isolation. Repository-contents caching depends on Bazel configuration and is not
remote action caching. The checked-in bazelrc selects no remote/disk cache service.
Bazel 9 enables a repository-contents cache alongside the download cache. Keep
these directories outside the consumer workspace, or explicitly disable contents
caching with `--repo_contents_cache=` in an isolated cold-cache fixture. Measuring
an empty download cache alone does not establish empty repository materialization.

## Implementation Closures

Release/source facades choose explicit repository specifications.
`release_repositories.bzl` materializes sources with catalog-independent helpers;
`release_metadata.bzl` parses descriptors without loading the catalog.
`source_files.bzl` inventories declared trees without importing CMake or rules.
`sdk.bzl` emits semantic SDK/component/command targets and a single private static
SDK descriptor with lazy runtime labels. `sdk_metadata.bzl` adapts direct `:sdk`
anchors for repository consumers without evaluating BUILD providers. Neither file
belongs to physical source extraction's load closure. Facade/command/accessor
maintenance can re-evaluate bindings while equal physical source specifications
and extraction implementations retain reuse. No descriptor includes live lock or
constraints bytes; source-only queries read no runtime installation.

`tool_repositories.bzl` owns physical extraction without selection, compatibility,
operator or model loads. Compiler payload inspection uses the declared bootstrap interpreter and the common
isolated process adapter, observing its complete interpreter/parser/script inputs.
These inspection inputs do not enter the semantic target payload. It is a separate tracked repository
watching the inspector, selected parser package tree and compiler distribution.
Inspector or pyelftools changes repeat inspection without entering physical extraction's
load closure. Semantic constraints/platforms and toolset bindings are separate again.
They reference real compiler Files instead of copying/mirroring compiler trees into
SDK repositories. Equal v1 payload digests retain compatibility values even when
inspection implementation inputs change.

Selection/adapter changes can repeat semantic work while retaining physical
extraction. The graph separates the implementation/input closures contributing
to those identities; the operator branch has no edge into extraction or BUILD
consumers. Equal archive bytes alone are insufficient if extraction's own closure
changes.

```mermaid
flowchart TD
X["Physical extraction implementation and archive spec"] --> P["Extraction identity"]
  C["Compatibility/selection code and tracked inputs"] --> S["Selection identity"]
  S --> M["Descriptors, snapshots and BUILD consumers"]
  P --> M
  R["Operator-only adapter"] --> O["Local invocation capability"]
```

Image rules and runtime/importer adapters own action registration and CMake model
interpretation. Sessions and projections retain action-local state; source templates
are complete declared runtime data. Script, template, runfile or dependency-layout
maintenance can invalidate image actions, including unrelated units when their
complete role-specific tool closure changes, but must not enter physical extraction implementation
closures. Byte-identical models/recipes do not alone preserve upgrade cache entries.
Steady-state edit/replay measurements use a fixed implementation. Equal facade-selected repository specs
and unchanged implementations/inputs reuse materialization even if extensions run.
Names, declarations and output paths remain observable cache inputs. Standalone
Python-default and test-matrix declarations can repeat extension evaluation and
analysis; changed tests and packaged documentation have their own invalidation.
These declarations do not belong to SDK/compiler extraction implementation
closures. Reusing existing interpreter repository names avoids introducing wrapper
identities, but does not establish equal raw action keys across implementation
changes. Unrequested interpreter versions need no cache deletion.

Public rules_python APIs provision hermetic interpreters and reviewed bootstrap
wheels. SDK-series version requirements and optional per-SDK version/host bindings
select one interpreter pair outside physical extraction loads. Only that pair
enters selection.json; unselected mappings do not enter its bytes. SDK-owned
callbacks separately perform live resolution, stable projection, artifact selection,
binary installation, locked source builds and runtime binding. The SDK extension
declares these specs without reading generated pins. A stable
snapshot's dependency on its local resolver enforces refresh before repository
cache validation. Binary installations do not load source-builder code or watch
the SDK backend. Source repositories depend on that complete locked backend.
Import and action runtimes share installed package roots. Runtime binding loads only
lightweight package-label helpers; bootstrap wheel acquisition and lock parsing
remain outside that binding. Fixed test packages use a development-only pip.parse
hub with a separate minor-version selection. Consumers have no Python
initialization phases or forwarding files. See [ADR 0005](0005-live-python-resolution.md).
Standard py_binary launchers and their FilesToRunProvider own BUILD import setup
and runfiles. Complete launchers, interpreter files and package roots enter action
inputs, including action templates. Launcher/version/runfile implementation changes
can invalidate dependent actions; equal snapshots alone do not preserve old keys.

## Native Producer Action Boundaries

Configure captures native command order, working directories, output/byproduct
sets and dependency edges. Generator planning selects the active component closure
and emits canonical per-connected-producer recipes and complete File bindings.
Each independent closure has its own expanded Bazel action. Its key excludes the
whole model, unrelated candidates and other generator recipes; selected runtime
and tool distributions remain complete inputs. Configuration support is a separate
copy group. Per-unit compiler actions select individual generated Files, including
binary dependencies of native assembly, rather than the whole generator tree.

Native publication producers share the executor and projection mechanism. The
conditional blank_ota_data target is separate from compilation and is demanded by
package assembly, with native offset/encryption metadata. Its projected action
excludes unrelated model/configuration support; the package consumes each owning
layout and a canonical index. Absent targets produce an empty list rather than
placeholder bytes. Native publication changes can invalidate the producer and
package; compiler reuse still depends on unchanged projected compiler inputs.
The command's package label flag and port setting are cleared after actual package selection
at their respective incoming boundaries. Operator parameters and files remain
outside firmware/package actions. Otherwise equal direct/selected package paths are
covered by analysis tests; actual cache hits require separate execution evidence.

Native commands run with stable relative source/build aliases in isolated scratch
state. This preserves the native embed script's deterministic path comments across
sandbox locations. No persistent producer workspace, Ninja build database or private
cache exists. Missing outputs, unknown tools, unsupported shell protocols, cycles
and output escapes fail. Signing requires an explicit supported contract and is
not silently imported into ordinary cached actions.

Custom CSV and CA Files are configuration-owned cmake_inputs. They can rerun Configure;
CSV contents can change native layout decisions. Downstream compiler reuse depends
on unchanged projected recipes and File bytes. Standard SDK files retain the complete
SDK configure boundary. Different owners do not automatically share outputs.
Implementation/model/path changes may invalidate old action keys once without
changing immutable SDK/tool/component extraction specifications.

Unit/analysis tests establish these projections and producer behavior. SDK-free
nested tests execute individual compiler/archive templates, source and condition
changes, server restarts and disk-cache replay. These are measured local fixture
results. They do not establish remote execution, cross-worker reuse or the complete
SDK/chip matrix. See [Testing](../testing.md) for real SDK validation scope;
equivalence of recipes alone is not evidence of cache hits.

## Complete Inputs

Keep complete SDK/import/tool/Python watches and declared defaults, Kconfig, partitions,
requirements/constraints, descriptors and adapter Files. Arbitrary CMake/Python reads
and glob/directory membership are not fully described by File API input lists.
No incomplete fingerprint or private application cache may hide changed inputs.

Configure excludes native source bodies/options and projects declaration graphs to
selection/manifest data. It consumes complete SDK/import trees and selected tools/
runtime. One CMake/Ninja snapshot serves all projections. Declared File inventories
are prefix-indexed, while actual TreeArtifact children are enumerated at execution.
A canonical logical-path lexical index in the configuration tree shares previously
read SDK/import dependencies with planning. Native/generated files retain their own
producer/input edges. The index contains no source bytes and is not a compiler input.

Planning retains complete configured support and source inventories. Context-keyed
header closures and immutable shared input sets avoid repeated graph traversal,
sorting, hashing and marker emission. These computations preserve the actual union
of compiler Files and stable recipe/object paths. Macro scopes, arbitrary textual
suffixes, forced inputs, assembler data and opaque response-file fallbacks remain
complete. Dependency files do not automatically narrow these sets.

Changing native code repeats planning and affected unit actions, followed by member
archives and downstream stages when their actual inputs change. SDK/import bodies
can repeat CMake too. Equal projected recipes and complete File inputs preserve
unrelated objects. A source-body change with unchanged textual directives can leave
the lexical index equal; the source File still invalidates its compiler action.
Different labels/configurations own separate output paths. Repository-only component discovery and Git acquisition are absent from the
production importer runtime. Shared manifest and actual BUILD adapters remain complete
inputs. This separation does not prune installed Python package trees or per-process
runtime validation. Complete selected runtime changes
can invalidate all consuming actions, including a one-time broad invalidation after
adapter implementation maintenance. This is distinct from steady-state reuse.

Indexes, context memoization and set factoring are internal work reductions. They
introduce no repository extraction dependencies, persistent compiler cache, new
selection policy, automatic cross-owner sharing or weaker source watches. See the
[cache reference](../reference/esp-idf-cache-audit.md).

## Python Live And Snapshot Boundaries

SDK declarations and toolchain registration do not read Python installations or
resolved locks. Source-only SDKs use execution_hosts=[] and contribute no toolchains.
Selected execution-host registries can analyze several declared SDK capabilities;
independent unused Python pipelines remain lazy. Local interpreter selection
observes the original SDK version file directly, alongside its generated release
descriptor. A mutable series change must refresh that selection through populated
repository caches. Immutable catalog selections have no local-source watch;
equal selected descriptor bytes preserve downstream snapshot reuse. Worker
resolution visits its own fresh local base. Graph-wide operations deliberately broaden evaluation.

A new server refreshes selected moving constraints and live indexes; equal resolved bytes preserve stable snapshots,
package specifications and descriptors. Do not freeze or reproducibly contents-cache
the live resolver. An action-cache hit does not replace this earlier resolution;
network-free image actions do not imply an offline server restart. Changed pins, artifact hash sets, indexes or backends legitimately
invalidate provisioning and full runtime-consuming actions. Source build paths remain temporary; repository specs use canonical labels. Upstream
source-wheel nondeterminism can still limit byte reproducibility. See
[ADR 0005](0005-live-python-resolution.md).

## Physical Identity And Provenance

Full selected archive hashes, executable host and role/layout specs determine physical
materialization within the shared extension authority. Mirror URLs merge deterministically.
SDK-specific descriptors retain provenance. Compiler inspection does not change the
identity of its archive. Compatibility compares the complete target payload contract,
not SDK names or unselected host inventories.

Unselected-host inventory maintenance may re-evaluate metadata but must not re-extract
selected bytes or rename equal compatibility values. Changing selected bytes remains
real invalidation. Guard original manifest/inventory/hash consistency; changing two
copied descriptor fields together cannot bypass provenance checks. Constraints and
platforms remain stable when adding unrelated compatible contracts.

Operator-only implementation must not enter image action inputs or extraction
closures. Provider forwarding is not a tool/file edge. Shared Python validation or
SDK generators remain legitimate image inputs; do not misclassify them as operator
code. See [ADR 0011](0011-execution-tool-cache-boundaries.md) and
[ADR 0012](0012-operator-local-flashing.md).

Compile/archive expansion binds real tool/source Files and owner labels in
Starlark. Each action's ordered response support is projected independently from
the complete planning tree; changes to an unrelated response do not enter that
action's cache key. Canonical recipes, identities and object paths remain stable.
The dispatcher imports only the required process adapter, but complete selected
runtime/tool Files remain declared. A runtime implementation change can therefore
invalidate all consumers once. Sharing requirement parsing/lookups within one
process never reuses a validation result on another worker. See
[ADR 0002](0002-native-artifact-stages.md) for the template scheduling boundary.

## Observability And Verification

An `EspIdfConfigure` action/execution log establishes configuration work. Repository
starting/progress messages and analyzed action keys prove neither execution nor misses.
Record materialization stamps, model bytes, configured targets, artifact reachability,
raw paths/arguments/environments/input DAGs, executed spawns/cache hits and hashes
separately. Do not hide initial setup behind a query/warmup.

Tiny fake-source/tool tests exercise real repository implementations across restart,
selection/facade/catalog/inspection/compatibility/operator maintenance, membership
changes and selected-byte invalidation. Inspector invalidation probes request the
payload repository explicitly and require a poisoned inspector to fail while physical
extraction stamps remain equal. A cached downstream toolset query alone does not
establish that inspection ran or that its watched inputs were checked.
A fresh consumer's first command must build
real generated configuration outputs with empty declared repository/action caches.
Synthetic backends prove wiring, independently from real SDK compatibility.

Real image tests compare unchanged, native source edit, source return and a
clean-output disk replay. Require positive hits, no unexpected local image
spawns and byte-identical restored outputs; report any permitted launcher preparation
separately. One local replay does not establish remote transport, cross-worker bytes
or hardware behavior. Selection/parsing/analysis is not native execution evidence.

Build-stage canonical indexing, factored File bindings, GCC-observed original-source input projection,
link projection and compiler tool roles are specified in
[ADR 0016](0016-canonical-build-projections.md). Defaults retain their raw CMake
input boundary; distinct image owners retain independent objects.
