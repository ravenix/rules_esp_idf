# Action identities and compiler inputs

[Documentation](../../README.md) · [Topic index](../esp-idf-cache-audit.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Image Action Identity And Sharing

`EspIdfCompilePlan` resolves the active SDK/native/ordinary graph into per-unit
recipes and input bindings. Bazel >=9.0.2 expands declared actions.map_directory
templates into one `EspIdfCompile` invocation per active unit and one `EspIdfArchive`
invocation per component archive. Each has a distinct cache entry and progress
message. Bazel schedules concurrency; the backend has no compiler threadpool or
persistent object cache. Output trees contain individual children, not separate
public BUILD labels. The template API is experimental and pinned/tested. Separate compile/archive
templates preserve their mnemonics and the object-tree completion barrier before
archive expansion. Parallel per-unit execution is controlled by Bazel; planning
and late source selection are not split into speculative analysis targets.

An image's chip transition configures its independent config, project and complete
component roots. A declaration shared by several images has one
configured instance per chip and remaining Bazel configuration; image names are
not configure inputs. Distinct chips stay isolated. Direct configuration builds
require an explicit chip setting. Additional configured targets or Python/tool
preparation variants do not alone prove extra executed compilation.

Analysis cannot read CMake outputs to generate targets, selects or transitions.
It declares templates whose execution-time callbacks inspect generated File
entries. The callbacks cannot decode arbitrary recipe contents. Directory entries
identify sources, input sets and archive members. Canonical recipe JSON retains
the tool protocol; GNU response files carry ordered driver arguments without
parsing recipe JSON or importing graphs in the ordinary per-unit launcher. Starlark binds
actual compiler/archiver Files and adds only each action's own response supports.
Complete tool/runtime Files remain inputs. Generated child progress names the
producing target and relative path; display labels never rename recipes/objects.
This is a forward-only execution expansion, not deferred target analysis.

Dependency groups preserve member identities and ordered effective interfaces.
Their kconfig_conditions are typed canonical programs in Configure/planning inputs,
not blanket compiler inputs. Changing grouping or conditions can rerun configuration/
planning without changing individual member recipes. Group names do not identify
member objects or archives. A changed inactive source reruns source indexing;
equal lexical/membership records preserve planning and emit no inactive unit/archive. Every candidate target must still analyze;
Kconfig roots, repository acquisition and generated-File preparation are not pruned
by late selection. An independent active path may still select a shared member. Shared
adapter implementation changes can invalidate the complete declared runtime; that
upgrade effect is separate from steady-state replay. Internal metadata remains
declared under target-owned paths and participates in normal action caching.

Stable source/component identities keep object/member basenames independent from
source bytes, model hashes and list positions. Source-list edits add/remove unit
entries without renaming unrelated objects. Compiler recipes project actual
settings, interfaces, generated inputs and metadata substitutions. An unrelated
model-field change can rerun planning without invalidating every object.

Every image retains its own output paths. Equal dependency lists, equivalent
defaults, different metadata configurations or publication labels do not establish
cross-owner object sharing or link interning. Image metadata can reach many
units through headers/public settings; descriptor-only recompilation is not a
universal guarantee. Inactive directive/membership edits can rerun planning but emit no unit/archive
actions. Canonical model bytes and settings support stable projection; raw paths,
arguments, complete tools and input contents still determine actual reuse.

Configured configs own actual native table publication; images forward those handles. Cross-config placements
own compatibility-proof actions and native layout projections when present; a
configuration without a producer emits no replacement table. Shared image/table
contexts reuse the table without another compatibility action. Checks consume
models, selected tables, explicit resources and actual native outputs, never image
ELF/BIN, and do not enter compiler/link input sets.
Equal table bytes do not establish cross-owner action reuse. Table descriptors bind
the semantic SDK/chip/CSV/binary/settings contract; full image-model hashes remain
in placement evidence. Publication target names and the stable partition_table.bin name determine filenames, without
renaming image/compiler outputs. Renaming a partition or package can preserve its
upstream image work. Runtime implementation upgrades may invalidate all actions
through complete selected runtime inputs; measure reuse within a fixed implementation.

## Native File And Include Projection

Analysis separates supported translation units from internal additional Files;
public hdrs and internal srcs remain complete declared planning inputs. Logical
include strings project through only the owner's declared File metadata, not
header contents or a filesystem search. External aliases and generated output
roots are resolved internally. Attribute order and stable deduplication preserve
precedence; one logical source/generated directory projects source-first, with
lexical physical-path ties within each kind. Independent directory matches fail.
Changing declared membership can change a path match or expose ambiguity, while a
pure header-content change cannot rename paths or outputs. See the
[build API](../build/components.md#native-declarations-and-manifests) for fallback and
special-path semantics.

Public include changes affect owners and their actual interface consumers; local
include paths stay local. Public headers retain separate provider-owned candidate
bindings for indirect/macro reads of internal Files, without exporting those Files
as headers. Those conservative bindings can invalidate additional compiler actions.
Native header/include metadata remains absent from Configure's graph projection;
SDK-backed Files still belong to its complete SDK inventory.

Body bytes reach their own translation unit, while a shared interface can reach
many conservative include scopes. These arrows show input/invalidation dependencies,
not extra targets. Equal resulting object bytes can still preserve downstream
archive/link reuse. This view isolates compiler/downstream inputs; directive or
membership changes can also repeat indexing/planning as described above.

```mermaid
flowchart LR
  P["Stable per-unit recipes"] --> A["Compile unit A"]
  P --> B["Compile unit B"]
  S["Source body A"] -->|"own File bytes"| A
  H["Shared header in both bound include scopes"] --> A
  H --> B
  T["Complete tools/runtime and required configuration"] --> A
  T --> B
  A --> OA["Object A"]
  B --> OB["Object B"]
  OA --> R["Ordered archive: equal member bytes can retain reuse"]
  OB --> R
```

Every shared stage helper derives its request as a sibling of its first output,
with `.request.json` appended to the primary basename. Tree requests remain outside
their TreeArtifact. Output order is stable; another resource adds a request without
renaming existing resources or requests. Request layout, Starlark/runtime changes
and changed compiler arguments can invalidate caches at upgrade. Subsequent normal
edits retain the per-unit/archive templates and stable projected recipe contract.
No additional SDK/source view, extraction or repository-implementation dependency
is introduced by the analysis helper.

## Configuration And Input Boundaries

Separately declared native application/ordinary source bodies, embedded payload
bytes and native linker-fragment contents are not CMake configuration inputs. Their declared graph
and metadata projections, manifests, Kconfig and relevant
configuration files remain inputs. Standard partition CSVs are already in the full
SDK inventory consumed by Configure/layout/table validation; cmake_inputs
binds custom project resources, including generated CSVs and SDK-origin custom
project paths. CSV changes can affect native CMake selection, so table-only
invalidation is not guaranteed. A native body edit must be able to invalidate
compilation without rerunning configuration. SDK and imported CMake trees are
conservatively complete configure inputs: a body edit there may repeat CMake. This
also applies to example files accessed through the public SDK source repository.
Dynamic reads, directory membership, globs and textual includes with arbitrary
suffixes make extension-only filtering unsound.

Native resource assembly uses a declared per-file generator and resolved SDK ASM
context. One changed payload regenerates its own assembly; compilation can also
repeat for C units whose complete conservative candidate scope contains the payload
or generated assembly. Per-resource generation does not imply producer-only work.
Active linker fragments flow through the archive index into ldgen.
Alwayslink requests retain their component archive with scoped linker state.
`local_deps` affects compilation/linking without re-exporting the consumed public
interface. Local includes/defines affect only the owner; internal Files can remain necessary
indirect inputs of public headers without becoming public header declarations.
Pure embedded nodes and edges are excluded from the configuration projection.

Configuration emits canonical `model.json` plus a support TreeArtifact containing
`textual_inputs.json`. One completed File API/Ninja snapshot serves all CMake
projections. Declared regular Files form an indexed inventory; actual TreeArtifacts
are enumerated during execution. The lexical adapter preserves distinct configure
quoted-edge and compiler directive projections, including conditional branches.
Its canonical logical-path records seed `EspIdfSourceIndex`, which reads new native/
generated Files and publishes closed CPP and linker-reference projections. CompilePlan
reads only model/index metadata. Body edits with equal directives/membership
preserve planning. Empty directory membership remains explicit.
The index is internal metadata, not a compiler input or a substitute for source Files.

Paths in models and archive indexes must use relocatable logical roots rather than the
producer's sandbox. CMake-canonicalized physical aliases of explicitly declared
repository roots map to those same logical roots, including contents-cache paths
under local execution. Their parents/siblings are not authorized roots. A repeated configure action may emit identical model bytes;
downstream reuse still requires equal action definitions, output/input paths and
all remaining inputs. Generated support-tree content also participates.
Configure-time links to declared source Files are materialized as portable copied
support Files. Their bytes remain real compiler inputs; model equality does not
hide changes to the original source.

Repository-only candidate discovery, Git/integrity CLI files and ELF inspection
packages are not production importer inputs. CMake/toolchain source templates are
complete declared importer data, including transitive Jinja imports/includes. Jinja2
and MarkupSafe are complete selected runtime inputs. Their environment/template cache
ends with the operation; no persistent bytecode or output cache is created.
Configuration/planning sessions and named header scopes keep no persistent cache.
Moving scripts/templates or changing package inputs can invalidate image tool closures
even with equal projected bytes; measure upgrade invalidation separately from reuse
under one fixed implementation. Shared manifest semantics, offline solver, Kconfig/CMake adapters,
installed package trees and runtime validation remain complete declared dependencies.
This separation removes no required SDK/runtime input and introduces no private cache.
Complete SDK/import trees remain configure/SDK-index/link inputs. Native indexing consumes their closed metadata projection. Compilation consumes
the bounded complete original source/header/forced/generated/configuration union.
Unused configuration definitions are not filtered, and unknown compiler specs
retain conservative native link inputs without content-hash capabilities.
No compiler consumes the whole model, plan or support tree. Body-only edits
repeat indexing while equal directives preserve planning.

Planning memoizes header closures by ordered search context. A macro scope is
traversed once as a multi-root graph, not as a separate closure for every member.
Input sets are factored by identical unit membership; disjoint groups emit one
marker per distinct File. Bindings preserve each exact original File union. These in-action memo tables expire with the
action and cannot hide input changes. Set partitioning can differ internally while
the compiler's actual File union and recipe bytes remain equal.

Candidate sets retain arbitrary suffixes, relative textual includes and conditional
branches. Other declared translation units are excluded unless textually referenced;
macro includes retain the applicable complete scope. Opaque compiler
response files retain the complete declared source/configuration inventory,
because their arguments may add arbitrary search paths or forced inputs.
Literal assembly `.include`/`.incbin` files and forced-header edges are also bound. Native execroot quote scopes
use declared native inputs and explicit SDK interfaces. Conservative scopes can
still over-invalidate probing/direct compilation; depfiles alone cannot prune
these templates. Unused `sdkconfig.h` values preserve equal projected definitions
and dependencies, allowing original-source compilation to reuse cached objects.
Macro provenance and warning behavior remain intact. ASM/unsupported modes retain
conservative direct compilation. First builds pay extra probe/filesystem-preparation
costs. See [ADR 0016](../../adr/0016-canonical-build-projections.md) for proof boundaries. Equal settings do not imply
cross-label/chip sharing.

Link planning selects active fragments, external archives, additional linker
inputs and literal CPP/GNU ld references, regardless of filename suffix. Opaque
options/references and GNU LTO inputs retain all native Files. Library flags
resolve declared matching libraries; directory searches retain their native
contents. SDK/import/configuration inventories
remain complete. A thin link recipe excludes compile/config metadata it does not
read. Image conversion consumes an independent argument recipe plus ELF.
Linker preprocessing and ldgen execute within the link action; these internal
substeps are not independently cached. Context-bound partition-table and OTA
payload generation, checked placement and package metadata are distinct Bazel
actions. Package metadata consumes only its checked partitions/evidence and bound primary table,
not full SDK sources. Complete selected tools/runtime can still broaden invalidation.

A placement-only edit or package membership/publication rename has no backward edge
to image compile/link/conversion. An image placement uses its own or an explicitly
selected configuration-owned layout. The bootloader needs no application CSV
binding; CSV contents affect its placement checks and packages, not its own
Configure action. Changes to a shared defaults File still repeat bootloader
Configure even if only an unused filename value changed. Application CSV changes
can affect CMake, generated settings and broader projected compiler inputs. Conversion consumes the model, so there is no
universal CSV-only packaging invalidation promise. Table/partition identities and paths
are observable; byte-equivalent data across different owners does not imply raw
cache-key equality. Publication proof validation gates successful package creation.

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)
