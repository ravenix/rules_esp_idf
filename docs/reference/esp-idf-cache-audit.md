# ESP-IDF Cache Boundaries And Verification

## Scope

This reference describes reusable work, invalidation boundaries and the evidence
needed to verify them. Architecture contracts live in the [ADRs](../adr/README.md);
commands and matrix coverage live in [Testing](../testing.md). Generated graphs,
execution logs, profiles and output hashes belong in reports outside source
control. Action counts in a fixture are measurements, not universal budgets.

## Configuration And Publication Boundaries

Projects are action-free. Native projects declare names; imports expose exact
CMake inputs and resolve metadata during execution. Raw image output basenames
follow target names, so generated metadata never changes the analysis graph.

Configs resolve independently from their own ordered defaults and definition
Files. Shared source defaults avoid repeated policy values. Application-only
Files belong only to application configs; bootloader configuration needs no app
Configure output or custom application CSV. Common defaults may name that CSV
without declaring it as a bootloader input. Editing a shared defaults File can
repeat every consuming Configure action even when values resolve equally. Stable recipes and bound
children still determine downstream unit reuse. Native imported Kconfig outputs
are published exactly and checked against their model rather than regenerated
against another component scope.

Each chip-configured config owns a single set of native table actions forwarded
through images. DefaultInfo does not request tables. Layout output groups demand
only configuration/native generation, never objects/ELF/BIN. Cross-config placement
checks have separate compatibility-proof actions. They compare actual native
output or explicit non-OS settings/resources; no table is copied or inherited.
Placement/package changes add no compiler/link inputs. Additional placements of
one image retain one compilation owner; distinct image labels retain distinct
outputs. Package ordering cannot select a conflicting layout.

Implementation, runtime/protocol and action-owner/output-path changes can cause
one-time invalidation. Equal archive hashes permit download reuse, not guaranteed
physical extraction or cross-owner action reuse. Cache deletion is unnecessary.
Measure steady-state reuse within a fixed implementation separately. Unit/static
and SDK-free analysis coverage does not establish real-SDK compatibility, native
cache hits, cold initialization or complete replay results.

## Cache Layers

Supported Bazel versions start at 9.0.2. Contents-cache replay must remain valid
after the producer output base is removed, including rules_python's interpreter
symlinks. Keys also distinguish the host OS and CPU. Directory-action API
availability alone does not establish this complete contract.
The repository compatibility regression uses independent producer/replay output
bases and a fresh shared contents cache; it does not disable repository caching.


| Layer | Reusable work | Invalidating inputs and limits |
|---|---|---|
| Archive downloads | SDK, explicitly selected application archives, compiler, CMake, Ninja and Python distribution bytes | Reviewed content hashes identify bytes. Equal downloads alone do not prove shared extraction directories. Interpreter declarations alone do not establish downloads; own tests request the existing 3.10/3.12 runtimes. |
| Materialized repositories | Extracted sources/tools, source views and descriptors | Repository implementation, specification, host, extraction layout and tracked inputs matter. Selection and compatibility inspection stay outside physical extraction's implementation closure. |
| Compiler payload inspection | Normalized v1 target-link fingerprint | Inspector source, complete reviewed parser package root and selected distribution are watched. Parser changes repeat inspection, retaining physical extraction and equal compatibility digests. |
| Moving SDK constraints | Current series constraints and observed digest | Local non-reproducible repository refreshes on server startup; explicit files remain tracked. Equal effective snapshots can preserve downstream work. |
| Bootstrap tools | Pinned host wheels selected by public rules_python APIs | Repository-contents reuse can avoid provisioning; a missing entry can require index/wheel access through the compatibility downloader. No bootstrap Bazel byte-cache guarantee is asserted. |
| SDK Python resolution/materialization | Stable locks feed independent binary/backend/source roots and runtimes | Selected live resolution refreshes on server startup. Artifact plans use Bazel hash-verified downloads; equal locks and implementations permit stable reuse. |
| Loading and analysis | Providers, configured targets and declared actions | MODULE/BUILD/Starlark/configuration changes can repeat evaluation and analysis, including standalone Python-default or test-matrix changes. Extra configured targets need not imply extra executed work. |
| CMake configuration | Canonical model and generated support tree | SDK/import inventories, graph declarations, manifests, defaults, Kconfig, CSV, adapters, selected tools and runtime are conservative inputs. |
| Source generation | Supported generated compiler sources, including certificate assembly/data | Own canonical closure recipe, complete required File bindings and selected tools/runtime; planning uses metadata and selection-only declarations. |
| Native resource generation | One assembly File for one declared binary/text resource | Payload bytes, logical name/mode, template and complete selected tools/runtime; source bytes do not rename output identities. |
| SDK source indexing | Canonical SDK/import membership and lexical metadata | Complete SDK/import File inventories; no model/configuration/native body inputs. |
| Native source indexing | Combined membership, CPP and linker-reference projections | Cached SDK index, native/configuration/generated Files; SDK bodies are not reread and native bodies do not enter planners directly. |
| Compile planning | Active JSON/response recipes, factored File bindings, ordered archive recipes and index | Full model and closed canonical source index. |
| Compiler input probe | Stable used configuration definitions and dependency/presence metadata per eligible Linux C/C++ unit | Original complete conservative unit input union and selected compiler/runtime role. |
| Native generator closures | Independently expanded output groups | Own recipe, source/configuration bindings and complete selected tools/runtime. |
| Individual compiler actions | One object per selected translation unit | Own recipe/responses, original actual source/header Files and projected configuration for proven Linux C/C++; complete original unit union for direct/unsafe fallbacks; complete compiler role. |
| Individual archive actions | Ordered component archives | Own recipe/response, member objects and complete selected tools/runtime. |
| Link planning/publication | Thin link recipe, native bindings and regular ELF/map Files | Canonical model/index metadata; publication copies only linked outputs. |
| Link | ELF, map and link-generated support | Archives, projected native scripts/data, complete SDK/import/config/resource inputs and selected tools/runtime. |
| Image/table/placement/package | Separate conversion, context-bound table/OTA payload, checked placement and manifest actions | Explicit artifact/evidence bindings; full selected build tools/runtime can broaden invalidation. |

The public image rule owns separate compile, archive, link and conversion actions;
a shared rule owner does not combine their cache units. ELF-only output-group requests
stop at linking. Checking and packaging retain separate targets and actions.

Every productive spawn, including expanded compile/archive invocations, carries
`block-network`. Bazel 9.3.1 fingerprints execution information; changing this policy
or the enforced CMake environment changes action identity. Measure implementation
upgrade invalidation separately from unchanged/source-edit/restart reuse within a
fixed implementation. Unchanged physical SDK/tool repositories must retain their
independent materialization boundaries. Policy changes require no cache deletion. Native spawn fingerprints do not imply
that disk/remote lookup digests change: transport caches may restore deterministic
outputs across policy changes. An isolation assertion must force actual process
execution with transport caches disabled, rather than interpreting a cache hit as
proof of blocked networking.
Remote-cache/execution transport remains outside the tool sandbox. External isolation
requires a supporting sandbox or worker policy and permits sandbox-local localhost;
standalone execution provides no enforced guarantee.

rules_python uses the ordinary BCR 2.5.0 release, including its module-version
patch. This source dependency is separate from SDK live resolution and snapshot
identities. A matching archive hash can reuse download bytes; registry metadata,
patches, extension identity and implementation load closures also affect repository
reuse. Selected interpreter/ABI changes remain legitimate runtime invalidation.

The module's `.bazelrc` enables strict action environments. It does not provision
a remote service or enable a disk action cache. User/CI configuration supplies
these caches. Availability, eviction, transfer costs and remote scheduling remain
outside the rules' guarantees. Interpreter/test-matrix maintenance may repeat
module evaluation and analysis and invalidate changed test or release artifacts.
It must not introduce test/documentation inputs into physical SDK/tool extraction
closures. Existing interpreter labels retain their composition identity; this is
not proof of identical raw image action keys across module revisions. Complete
selected runtimes remain inputs, including interpreter version, native libraries
and package metadata. Equal package pins do not allow sharing incompatible wheel
ABIs. Unrequested interpreter caches need no deletion.

Bazel 9 repository-contents caching is separate from downloads and action caches.
Keep cache roots outside the workspace; isolated tests may disable the contents
cache explicitly with `--repo_contents_cache=`. A cold-download claim alone says
nothing about repository-contents reuse. Action/download hits do not suppress the
live Python index check after server restart. Missing-index failure remains fatal.
Component discovery may need metadata and initially unhashed archive bytes; its
staging is separate from hash-bound physical reuse. Git staging and final repository
materialization can repeat work. Do not equate an upstream tree hash with an archive
SHA-256 or claim zero acquisition from populated action caches. Native pip distribution facts may require
a lockfile update on first pinned tooling access; they do not freeze live SDK resolution.

## Independent Project Source Reuse

Every migration example owns an independent MODULE and output state. It explicitly
imports `<sdk_name>_sources` through the SDK extension, optionally under an apparent
alias such as `esp_idf_example_sources`. This reuses the same physical repository
already provisioned for the SDK; it creates no second source download, extraction
or symlink view. The release catalog binds original source bytes through the SDK
archive integrity. Unrequested aliases do not change ordinary consumer builds.

Across root projects, a shared configured download cache can reuse verified SDK
archive bytes. Repository-contents reuse is separate: test it after removing producer
output bases, with an empty download cache and unavailable origin. Per-project
Runtime entry identities and live resolution retain their
existing narrower boundaries. Distinct projects do not promise shared configuration
or compiler actions. Original sources remain outside the rules' release archive.

An independent `http_archive` is still appropriate for a separately versioned
application. Pin reviewed integrity and extraction layout; exposing fewer files
does not reduce compressed download size. Hash mismatches fail without accepting
replacement bytes. The local archive-cache regression exercises this alternative,
not an extra download performed by each SDK example.

## Native Generator Projections

CMake's empty dependency-free phony source sentinels outside the build tree do
not produce files and do not enter the native producer index. This includes CMake
module-template regeneration bookkeeping. Real command/dependency paths still
require explicit declared roots and File bindings; source sentinels cannot hide
actual CSV/script inputs or authorize undeclared tool/project inputs. Complete
selected CMake/tool distributions remain Configure and generator tool inputs.

Generator planning consumes the model/configuration and selection-only declarations and projects active producer
closures into separate canonical recipes, input markers and output markers. Each
connected native closure has one expanded action. Editing another closure changes
neither its recipe bytes nor source bindings. Complete selected tools/runtime remain
inputs. Support copying has its own group; compiler actions consume individual
configuration/generated children rather than a blanket tree or full model.
Native producer paths use stable relative aliases, including path-bearing assembly
comments. Explicit CMake path tokens derive from their logical path, so adding
another mapped input does not renumber existing bindings. No hidden Ninja execution or persistent producer cache exists.

Custom CSV/CA Files belong to project cmake_inputs and can rerun Configure.
Standard SDK inputs retain their conservative complete inventory boundary. A CSV
change can alter native CMake layout decisions; only unchanged projected unit
recipes and input bytes permit unit reuse. Different configured owners retain
separate output paths. Upgrading adapters or action protocols can invalidate broad
action sets once without changing physical archive extraction specifications.

Native publication uses the same independent producer templates. Configure captures a single output-indexed native graph. Compile, layout and
publication demands project independent closures; native flash registrations supply
auxiliary artifacts and placement contracts. A package demands publication
trees from all contributing configurations, checks their layouts and deduplicates
identical native outputs. The OTA producer binds its native size argument, script
and complete worker runtime/tools, with only configuration support it reads. A
change to unrelated configuration support does not alter that projected recipe.
An empty index represents an absent native target; package assembly emits no fake BIN.

The SDK-owned `//tools:flash` executable selects its SDK directly. Shared
`@rules_esp_idf//tools:package` and `//tools:port` settings supply invocation inputs.
The command binds exactly one local runtime; source `:sdk` has no executable edge.
Package and runtime boundaries clear both settings after actual package selection;
Python action tools apply the same normalization. A port change alters invocation
configuration/environment without changing firmware/package/runtime artifact paths.
Another command adds only its own dependencies. Equal physical SDK/tool/component
archive specifications retain their existing extraction identities. SDK descriptors
contain static provenance and lazy labels, with no live locks/constraints bytes;
metadata-adapter and command implementations are outside physical extraction loads.
Owner/label/descriptor changes may cause one-time analysis/action invalidation.
These invariants do not imply zero rebuilds on upgrade or establish executed cache
hits; replay and graph checks remain separate validation.

Changing only bootstrap Python can repeat repository tool execution and compiler
inspection, but does not change immutable archive specifications or add the
bootstrap interpreter to target-payload identity. SDK Python version/binding changes may
change SDK snapshots, wheel ABI and dependent actions; they do not re-extract SDK
sources. Adding an SDK or editing an unselected catalog series may
reevaluate declarations and selection repositories while unchanged selected
descriptors, locks and projections preserve downstream content reuse. The selection
JSON contains only the selected interpreter label and version. Its repository name
and downstream runtime/binding names are stable; implementation/specification
changes can still cause one-time invalidation and need no cache deletion. The
catalog load remains outside physical extraction implementations. Catalog edits
may reevaluate Python selection, but only the selected label/version enters the
stable descriptor; unselected release or constraints/Python entries do not enter
its serialized bytes.
The declaration-only bridge canonicalizes SDK and host-set order without reading
SDK/runtime repositories. Reordering equivalent declarations preserves its bytes.
Changed declarations repeat shared execution selection; equal physical specs keep
their materialization boundary. The source facade and execution registration have
separate implementations; registration contains labels, not installed runtime reads.
Python interpreters retain their static MODULE declarations and rules_python
namespace, with no new registration authority or distribution wrappers.
Additional SDK runtime bindings can still broaden execution-toolchain analysis;
this is distinct from flash's single-SDK graph. Shared tools or snapshot changes
retain their legitimate invalidation. An implementation upgrade can invalidate
repository/action work once and is not a steady-state cache regression.

Unit and SDK-free analysis tests exercise native metadata/producer graphs,
source-aware identities, package checks and normalized artifact paths. Nested
SDK-free tests execute compiler/archive templates and local disk-cache replay,
including edits to inactive sources and equivalent Kconfig conditions. These
fixture measurements do not establish remote execution or the complete SDK/chip
matrix. [Testing](../testing.md) records real SDK validation separately;
recipe/path equality alone is not a measured cache hit.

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
[build API](esp-idf-build.md#native-declarations-and-manifests) for fallback and
special-path semantics.

Public include changes affect owners and their actual interface consumers; local
include paths stay local. Public headers retain separate provider-owned candidate
bindings for indirect/macro reads of internal Files, without exporting those Files
as headers. Those conservative bindings can invalidate additional compiler actions.
Native header/include metadata remains absent from Configure's graph projection;
SDK-backed Files still belong to its complete SDK inventory.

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
costs. See [ADR 0016](../adr/0016-canonical-build-projections.md) for proof boundaries. Equal settings do not imply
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

## Manifest Source Catalogs And Offline Selection

Each public manifest repository registers one root and exports :components,
//components:<resolved-identity> and :catalog. Registry names retain arbitrary
namespaces, with upstream default normalization for shorthand. Git/local identities
may be unqualified. Identity/source bindings remain distinct from native CMake names;
all import/aggregate resolution uses the same map and rejects name collisions. Physical component sources are deduplicated across roots. The components
extension acquires possible immutable candidates before BUILD,
without chip/default/Kconfig selections. The SDK solver chooses the active solution
offline during configuration. Overlays retain version checking and never fall back
to the registry after a mismatch. Raw archive/Git repositories have immutable
specifications independent of SDK/image selection. Component-tree and archive-byte
hashes serve separate integrity checks.

Source body changes preserve acquisition metadata. Changing a root or transitive
manifest can repeat candidate discovery, while equal physical repository specs reuse
materialization. SDK/runtime fingerprints preserve complete parser/runtime inputs.
Local source views retain complete watches and can re-inventory changed bodies
without changing catalog registrations. Defaults/Kconfig/chip select within the
available candidate graph and do not change its physical source identities.

Additional unselected candidates can repeat conservative configure/planning work.
They never become blanket compiler inputs. Compiler actions bind their own projected
recipes, actual sources and bounded complete header/generated inputs. Inactive
branches emit no compiler/archive actions even if their possible sources were
acquired early. Minimal per-image downloads and lazy registry access for every
sibling registration are not promised. Metadata/staging reevaluation is distinct
from raw repository extraction reuse.

Bzlmod's observed catalog snapshot and an explicit refresh discriminator control
mutable registry/Git metadata. Python's live-index policy remains independent.
Fresh snapshots with open ranges can select newer candidates. No checked-in generated
catalog or preparatory command is needed for the first build.

## Tool Provenance And Physical Repositories

Physical tool identity includes the full archive SHA256, executable host and
extraction layout. Automatic and explicit selections can converge within one
module-extension namespace when they select the same physical specification.
SDK provenance belongs to bindings; compiler trees are not mirrored into image
configuration outputs. Selection, adapter or compatibility-inspection edits must
not force re-extraction of an unchanged distribution merely through load coupling.
See [ADR 0008](../adr/0008-repository-cache-boundaries.md).

Compiler compatibility is a separate identity: inspected compiler payload,
CPU/ABI flags, release, sysroot and libc contract. Selected physical executables
remain action inputs even when their compatibility identities agree. Inspecting
only a version string or excluding host payload bytes from an action is unsound.
Unselected host inventories must not redefine the selected tool specification.
See [ADR 0011](../adr/0011-execution-tool-cache-boundaries.md).

SDKs can share physical compiler/Python downloads without sharing configured
image actions. Returning to a prior chip/settings can recover prior cache
entries when every action definition/input and retained output matches. A shared
archive or an equal compatibility digest alone does not establish that result.

## SDK-Owned Live Python And Backends

Local SDK interpreter selection directly observes the original version metadata
and the generated SDK descriptor. Switching a mutable SDK series must select its
required Python minor through warm repository caches; unrelated interpreter
inventories and source bodies do not belong in the stable selection bytes.
Immutable catalog selection has no local-source dependency.

Each selected SDK runtime has a local demand-time entry that refreshes its live
resolver before stable repository validation. Worker entries refresh the matching
SDK-local base too. An unused SDK must not visit invalid sources, interpreters or
resolvers. Loading multiple explicit runtimes deliberately broadens the selected
set. The SDK module extension declares specs without reading generated locks.
Reviewed bootstrap wheels use public rules_python repositories; SDK packages use
hash-bound artifact plans and the shared installer. Independent SDK/runtime roots
preserve version and execution-platform isolation. Index changes are semantic
provisioning inputs; reviewed-tooling mirrors are independent of SDK package indexes.

Each SDK owns one local live-resolution entry and a cacheable installed runtime.
Stable lock projections separate binary packages, the SDK setuptools backend and
permitted source builds. Hash-bound manifests feed Bazel downloads and public
PyPA installer installation. Import and BUILD tools share those roots. The source
builder watches the complete SDK backend; binary installations do not load that
implementation or watch that backend. Worker snapshots retain the same projections:
permitted source packages build on the import host with their locked backend, and
platform-independence checks reject native source results before installation.
Ordinary binary packages remain selected for the worker platform. A binary projection update can reinstall
its group while unchanged artifact blobs remain eligible for download-cache reuse.
Fixed development dependencies use a separate version-aware pip.parse hub; SDK
locks stay behind the lazy live barrier. There are no consumer SDK package hubs or
forwarding files. Bootstrap metadata dependencies use the complete reviewed
inventory without a custom allowlist; the public compatibility API owns BUILD
generation.

Image actions and compile/archive/producer templates execute the standard
py_binary FilesToRunProvider. Its launcher, runfiles, selected interpreter, complete
package data, metadata and native extensions remain declared inputs. The SDK
binding owns provenance and snapshot arguments; rules_python owns import paths.
The shared checked entry consumes declared lock/version inputs before dispatch.
Launcher, interpreter-patch or runfile-layout changes legitimately change tool
closures even for identical SDK locks; upgrades promise no action-key continuity.
Runtime binaries disable stamping; volatile workspace status is not a runtime
input. Per-process validation shares requirement parsing and
distribution lookup between version and wheel checks; every invocation still
checks that worker's compatibility. There is no cross-process stamp that could
hide another ABI/libc/platform. An unrelated package-pin or runtime-file change may
invalidate configure/compile/link actions. Source build paths remain temporary and specs use canonical labels. Upstream wheel
nondeterminism can still limit byte reproducibility; equal specs are not measured hits.

Python preparation transitions clear context/machine/request settings while
preserving worker/Python/snapshot selection. The BUILD chip setting is retained;
cross-chip runtime-preparation sharing is not promised. Compiler, CMake, Ninja
and Python for image actions belong to the selected execution host. Workers
must provide CMake/Ninja as well as the compiler/runtime. Host analysis does not
prove execution there. Operator flashing uses a separate local runtime.

## Determinism, Isolation And Remaining Costs

Strict environments, prefix maps, `-fno-canonical-system-headers`, redacted
compiler date/time macros, deterministic archives and generator environments
reduce unintended variation. These mechanisms alone do not prove equal image
bytes. Undeclared host reads, image-action network access and private persistent
subcaches would violate the action contract.

Operator driver code, device paths and baud rates are absent from image action
inputs. SDK/tool/runtime selection and complete inputs still apply to the package
that the driver consumes. Operator preparation can be chip-dependent without
allowing device arguments to alter image identity.

Conservative costs remain visible: full SDK/import/tool/runtime trees, inactive
indexing/planning inputs, separate object trees for each image, configuration/metadata variants,
per-action runtime/sandbox preparation and output-base-specific source-wheel specs.
Bazel uses normal action resource estimates, without rule-specific memory reservations.
Adapter code changes can invalidate all actions that declare that runtime once;
steady-state cache behavior is tested independently from that implementation change.
Mixed component/CcInfo graphs can also add analyzed variants. Narrowing any boundary requires evidence of complete reads,
provenance, source membership and independent SDK behavior; it must not silently
claim exact header discovery, cross-owner sharing or new target discovery.

Configure-owned scope indexing and separate SDK indexing contribute to initialization
cost. Native/configuration edits retain the SDK index; native indexing merges its
closed records with current declared native/support inputs. Measure cold configuration,
SDK indexing and the first plan, subsequent native edits, unchanged builds and clean
cache replay separately. Faster planning with a reusable index does not establish the
same speedup for the complete build; full tool/runtime inputs and per-action
preparation remain part of that measurement.

## Verification Method

Compare isolated snapshots with matching SDK/tool/Python provenance and explicit
image roots. Keep these evidence levels separate:

1. Download provenance and repository stamps establish materialization/restart
   behavior under selection, inspection and adapter edits.
2. Canonical model bytes establish semantic metadata equality. Configured-target
   counts describe analysis, including candidates unused by requested outputs.
3. Artifact reachability identifies required actions. Compare raw output paths,
   arguments, environment and complete declared input DAGs. An aquery key omits
   input contents and cannot establish an execution-cache hit. Bazel 9.3.1 aquery
   omits these compiler/archive templates and their execution-expanded children.
4. Normalized comparisons can explain path or semantic differences. Record every
   normalization; they do not establish raw identity or preservation of old entries.
5. Unchanged, source-edit, source-return and clean-output replay builds measure
   execution/cache behavior and image hashes. A source edit can preserve action
   definitions while changing lookup through its bytes.

The active SDK-free suite verifies provider/action boundaries, initialization,
source inventories, Python isolation and backend semantics. The real build probe
checks source-body changes leave configuration reusable, individual compiler invalidation,
optional/private dependency exclusion and clean disk-cache replay. Graph probes
report declarations and reachability; they do not perform the execution experiment.
Do not hide first-build setup or repeated edits behind undocumented warmups.

A replay must show positive disk-cache hits and byte-identical restored image.
Account for every local process in the unslimmed trace; allowed launcher
preparation is reported separately. A local disk-cache result says nothing about
remote transport or execution on another worker. Release selection, source
integrity, analysis, native execution, byte reproducibility and hardware acceptance
remain separate evidence levels. [Testing](../testing.md) records their commands
and explicit matrix limits.

Runtime tree fingerprints exclude transient Python `__pycache__` entries in both
live-directory and dangling-directory-link form. The latter can remain after a
rules_python temporary bytecode cache is removed. This exclusion preserves the
same inventory identity across cache lifetimes; ordinary runtime file contents,
executable bits, linked source directories and cycle errors remain bound.

## Security, Filesystem And TEE Artifacts

Signing and verification have a separate selected security runtime. Private key
Files enter their actual cryptographic actions; Configure receives the declared
logical identity/version, and V1 consumers receive the separately extracted
public key where the SDK requires it. A V2 private-key byte change therefore
does not invalidate Configure, compile, archive, link or image conversion.
Signed data binds its own payload without demanding compilation of its layout
image. Placement/package actions revalidate final bytes, SDK policy and public
evidence. ELF-only requests do not demand signatures or publication.

An integrated declaration API must preserve those action/input boundaries even
when the caller no longer declares a signed wrapper. A private-key-only change
may invalidate signing, verification and their publication consumers, not raw
conversion or firmware compilation. V1 public-key changes remain genuine inputs
of the SDK configurations and units that embed them. Any signed deployment table
must be separate from the unsigned semantic layout used by configuration and
placement; its signature must not enter that layout's descriptor/hash identity or
the firmware input closure. Package checks must bind both representations and
their evidence without weakening the existing layout/size checks.

Integrated image/raw-data signing preserves one signed-data owner through typed
raw-data partition reuse. Each consuming placement validates its own geometry
without demanding the owner's placement validation. A binary output-group demand
does not request placement, package or image compilation. Separate wrapper rules
and aliases are absent. Repeating the same signing selection on distinct targets
is not a cache-sharing guarantee. Config-owned V1 deployment tables are independently
signed and verified, with unsigned layout inputs retained. See the
[public API](esp-idf-build.md).
See the
[interface constraints](../adr/0018-signed-artifact-boundaries.md#declaration-interfaces-and-action-boundaries).
External/HSM signing is intentionally outside the contract, rather than a reason
to add network access or disable normal action caching.

Signing variants use `esp_idf_image(base = ...)` to retain one unsigned image's
compile/archive/link/conversion owner across explicit signer selections. ELF-only
demand forwards that owner's Files. V2 append actions bind one private key each;
changing only a later signer preserves the earlier signed prefix and reaches
only later append actions, final verification and affected publication. Explicit
package trust consumes public extraction outputs, never private Files.

SPIFFS and FATFS use independently projected native publication producers.
Each producer binds its declared content Files and SDK tools. FATFS metadata
preservation additionally binds an explicit timestamp; host mtimes are not an
undeclared input. A native-publication output-group request requires no app
compilation. Changing one filesystem payload preserves unrelated producer
recipes and compiler actions, subject to existing conservative Configure inputs.

Flash-encryption packages contain checked plaintext and public per-offset policy.
Device keys, ports and output directories belong only to isolated operator
commands; none enters firmware, signatures or package action inputs. The V1
runtime-selected workflow also preserves productive paths. Existing setting-based
commands retain the Bazel output-path qualification limit explained below.
Offline encryption creates an explicit deployment directory outside build actions.

One-time V1 packages add only public bootstrap/update intent and flash hashes.
The dedicated provisioning runtime, explicit port and runtime confirmation are
operator inputs. SDK eFuse preflight and first-boot device state are never build
inputs, repository acquisition inputs or cached signature/package outputs. V1
public verification Files retain their legitimate native compilation edges.

## Runtime V1 Selection And Bazel Output Paths

The V1 operator selects the already-built package directory and serial port at
runtime. Its SDK-local executable has no package/image dependency, so either
selection changes no artifact action or path. The native regression builds the
package, then the operator, and requires zero additional productive image,
signature, table, placement or package actions.

The existing flash/encryption adapters retain their buildsetting interface.
Clearing those settings preserves semantic input isolation, but Bazel 9's dynamic
output-directory baseline can still produce different `ST-*` paths after a
command-line setting changes, even when the cleared build options are equal.
This was observed while qualifying the operator boundary and corresponds to
[Bazel's output-path baseline issue](https://github.com/bazelbuild/bazel/issues/28989).
SDK-free provider forwarding alone does not establish cross-invocation path/cache
identity for that setting-based interface. No global naming flag, stripped path,
network opt-out, reduced input closure or uncached-action workaround is required
by the runtime-selected V1 workflow.

An independent TEE config binds a forward partition-table File, its own defaults,
explicit component selections and service YAML. Its generated interface headers
are canonical configured snapshots bound only to actual consuming units.
Application and TEE bodies retain separate compile/archive/link owners; shared
interface changes reach both required consumer sets. Application service imports
can declare their interface Files separately from
secure implementation Files when their native CMake branch is interface-only.
Sharing an implementation in an exported include scope legitimately binds it to
conservative macro-include/linker fallbacks; keep those complete File unions.
Public include directories contain interface headers, keeping implementation
directories outside consumers' textual-input scopes as in the SDK TEE example.
Shared interface edits can still reach broad native SDK include scopes under
the existing conservative header bindings; they do not carry the one-unit body
edit budget. Content-equal objects/archives retain their downstream cache reuse.

Native archive member names are ordered recipe data, preserving SDK linker
placement while retaining one
action per archive and the existing module object paths. Disabled TEE symbols
do not widen ordinary layout evidence. See [Testing](../testing.md) for executed
body/key/interface changes, input returns and disk replay; these contracts do
not establish hardware acceptance or remote-cache transport.
