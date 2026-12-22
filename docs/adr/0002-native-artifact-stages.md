# ADR 0002: Image Artifact Actions

## Status

Accepted. Defines action ownership, artifact obligations and cache granularity.

## Context

Bazel must know actions and their declared inputs/outputs before execution, while
CMake determines configuration-dependent source membership during execution.
The rule graph declares configure/generate/plan actions and compiler/archive
templates before execution. After the plan is built, Bazel expands the templates
into one action per selected translation unit and component archive. This preserves
a forward-only target graph without generating BUILD files or analyzing the model.

## Native Actions

`EspIdfConfigure` runs configure-only CMake and upstream Kconfig/manifest adapters.
It emits a canonical model plus a configuration tree with canonical lexical records
for subsequent planning. Shared CMake/Ninja snapshots and indexed source inventories
serve the metadata projections without narrowing the action's complete inputs. `EspIdfGeneratorPlan`
projects active native producer closures from the shared CMake snapshot. Directory
action templates expand independent closures into EspIdfGenerateSources actions,
each with its own canonical command recipe, required source bindings, configuration
support and complete worker tools/runtime. Shared producer dependencies form one
closure; unrelated generators do not share action inputs. Empty, dependency-free
phony source sentinels outside the build tree are CMake regeneration bookkeeping,
not producers. Excluding them grants no new input root: an actual command or
dependency still requires explicit logical mapping and complete File binding.
Declared source Files referenced by those sentinels remain actual recipe inputs.
Compile-order phony targets are traversed for generator dependencies, stopping at
compiler/linker stages and the model-bound linker-script outputs, which are
already owned by Bazel compilation/link actions. Script names or suffixes do not
select this boundary. Generator order-only dependencies use the same stage
projection and retain other required generators. Explicit, implicit and validation
File dependencies remain strict: a generator consuming a compiled output still
fails as an unsupported dependency. Native Python children use the same
selected runtime/package Files as their parent. Relative PYTHONPATH entries are
bound to the action execroot before entering a scratch working directory.
Configuration support
is copied separately, and compiler templates consume individual generated Files. Native edits can repeat this conservative stage; equal generated Files
still permit object reuse.
`EspIdfEmbedData` owns one native binary/text payload with its explicit logical
symbol name, complete selected worker runtime/tools and a declared assembly
template for explicitly declared resources. SDK trust bundles use their native
CMake embedding producer. Its regular output File enters
the compile plan. Pure resource nodes/edges and separately declared payload bytes
do not enter Configure; SDK-backed payloads also belong to its conservative SDK
inputs. Resource compiler actions use SDK-derived ASM contexts. Inactive candidate resource producers may execute, while inactive
components still emit no compiler/archive actions.
`EspIdfCompilePlan` selects the active SDK/native/ordinary dependency closure and
emits canonical per-unit recipes, GNU response files, shared input-set bindings,
ordered archive recipes and a separate relocatable archive index. The model
and canonical source index belong to planning. A separate SDK index owns complete
SDK/import inventories independently of configuration/native bodies. Native indexing
merges those closed records with declared native/configuration/generated inputs. Body-only edits preserve plan bytes
and inputs; missing lexical records fail closed. Planning reuses configuration-owned lexical records, context-specific
header closures and immutable input-set hashes. Each compiler receives projected
Files and its own recipe/response files; adapter indexes are not compiler inputs.

Starlark binds GCC/G++/ar roles to actual Files in the selected complete toolset,
using the selected GCC executable's existing sibling-driver protocol. It does not
infer repository names or convert logical paths into target labels. Compile
progress uses the source File's owner; a TreeArtifact child uses the producing
label plus its relative child path. Children have no independent BUILD labels.
Logical `$IDF`/`$GEN`/component roots remain relocation tokens in canonical recipes,
and recipe/object paths and compiler identities remain stable.

The process entry dispatches before importing configuration, graph and generator
adapters. A small Python launcher checks the selected SDK snapshot on every
process, then launches the bound driver with declared response files. The guard
parses active requirements and looks up distributions once, checks all versions,
then checks WHEEL tags against this worker's Python/ABI/platform/libc capabilities.
It keeps no persistent validation stamp. Two compile response files surround the
sandbox-dependent current-directory prefix map at its exact argument position;
SDK/configuration prefix maps, seeds, macro redaction and flag/member order remain
unchanged. Response quoting follows GNU driver syntax, independently of shell
quoting. Archives use ordered `rcsD` arguments, including empty archives.

A private Starlark capability marks module-owned runtimes that produce response
plans and execute their launch protocol. It forwards the existing Python tool
and DefaultInfo unchanged. Standard bindings additionally select a compiler-only
entry with the same snapshot and offer opt-in Linux C/C++ input/configuration probing. Execution toolchains
carry those private capabilities; existing public runtime labels remain unchanged. Unmarked custom
runtimes stay on JSON, including when their plan emits no response files.

Canonical JSON recipes and the operation/recipe/output invocation remain
available for complete custom runtimes. A private template environment binds
selected driver Files, response roots and tool exports. Custom entries receive the exact original arguments and can retain
the JSON protocol, including strict argument-count validation.
If a custom toolset exposes drivers only through a TreeArtifact, expansion keeps
the JSON path instead of fabricating child Files. Neither path drops complete
runtime/tool inputs or worker validation.

`EspIdfCompile` action templates expand into individual GCC invocations with their
own recipe, source, bounded header inputs and complete selected tools/runtime.
`EspIdfArchive` templates consume the ordered member objects for each component.
Bazel schedules their concurrency with its normal resource estimates and operator
resource budgets. Rules impose no custom compile/archive/plan resource reservations
or hard process memory limits. The backend has no compiler threadpool. The separate
archive template waits for the object tree to complete before expansion. Bazel 9.3.1 template invocations
inherit their template's mnemonic/environment; merging compile and archive
expansion would lose the existing mnemonic contract. Planning remains one action
because graph selection requires execution-produced CMake/Kconfig data. Ordinary
analysis cannot read it to create targets or preselect independent plan shards.
Compilers retain their complete bounded source/header/configuration union, including
conservative macro/forced includes. No separate compiler-probing stage is registered.
See [ADR 0016](0016-canonical-build-projections.md) for the retained planning and link boundaries.
`EspIdfLinkPlan` projects native inputs and a thin link recipe; an expanded
`EspIdfLink` consumes the archives/recipe and executes configured preprocessing/
ldgen recipes before final linking. Active native fragments flow through the
archive index, and native whole-archive requests use scoped linker state. Neither
mechanism creates configuration or compiler dependencies on fragment contents.
ELF/map tree children are copied to the public regular Files; image conversion
consumes its own argument recipe rather than the whole model. The plan/object/archive trees are available
through EspIdfCompilationInfo and named output groups without creating file labels.

Ninja metadata supplies exact membership and command protocols; Ninja never builds
image. No productive stage runs `idf.py`, nested Bazel, a package installer, registry
resolution/downloads, submodule initialization or an ambient SDK. Ordinary actions
and all generator/compile/archive templates carry the BUILD-only `block-network` policy;
expanded invocations and their children receive the same restriction. No image
attribute can enable acquisition. A supporting sandbox or worker policy enforces
external isolation; standalone execution does not, and sandbox-local localhost
is allowed. Bazel's remote transport and explicit networked test harnesses remain
outside this productive subprocess contract. Configure-only compiler capability checks
must use declared tools. Unknown generated sources, probes or producer protocols
need an explicit adapter or fail. No persistent Ninja workspace, private object
cache or application-managed dependency cache substitutes for Bazel inputs.

Vendor WiFi/PHY archives remain declared SDK inputs. Preserve incorporated object
libraries, crypto-driver composition, archive-member order, repeated SDK passes,
forced symbols, wrappers and system libraries. Object basenames remain suitable
for SDK linker scripts selecting named members; collision isolation uses directories.
Configuration verifies the complete resolved Kconfig digest before compilation,
including SDK-owned generator variants. Do not validate only a guessed option subset.

Strict action environments, deterministic archives, prefix maps, stable SDK version
metadata and redacted date/time macros reduce variability. Complete selected
compiler/CMake/Ninja/Python distributions and runtime data remain declared inputs.
These measures do not alone establish reproducible image bytes.

## Stage Request Identity

The shared BUILD action helper requires a nonempty output list. Its first File
is the stable primary output; the JSON request is a sibling named
`<primary basename>.request.json`. A regular `image/embedded/<token>.S` therefore
owns `image/embedded/<token>.S.request.json`; a native generator plan owns a separate request outside its TreeArtifact. Additional outputs
never select the request name. Callers supply no independent request-name option.
Output uniqueness supplies request uniqueness, including repeated embed operations.

Operation names, canonical request contents, selected complete tools/runtime,
execution requirements and runtime operation/request arguments retain their
contracts. Primary-output order is an internal identity contract. This request
layout can invalidate earlier action identities at upgrade; it uses no payload
content, list counter or new content hash and does not rename existing resource
outputs when another resource is added.

## Image And Checked Publication Contracts

Native and directly imported projects use the same independent generation,
planning, compile/archive, link and conversion pipeline. Raw ELF/MAP/BIN names are
statically derived from image targets; actual project metadata comes from explicit
native declarations or execution-time CMake metadata. Imported configs prepare
SDKCONFIG solely from their own defaults and publish their actual final Kconfig
outputs with a model-digest check.

Resolved `APP_BUILD_TYPE_RAM` selects a `ram_application` policy when the selected
SDK image has no matching flash size-check producer. The native `elf2image`
producer and exact arguments remain mandatory, and a matching flash policy is a
configuration/producer contradiction. Missing checks never imply RAM mode.
Linker scripts and RAM-region constraints remain SDK-owned. ELF/MAP/BIN retain
the existing action/output boundaries; runtime memory sufficiency and loading are
separate validation concerns. Legacy `APP_BUILD_TYPE_ELF_RAM` without native BIN
conversion is not supported by this artifact contract.

Each configured config owns demand-driven native layout and publication actions.
Images forward those artifact handles; normal image outputs remain ELF/MAP/BIN.
The native table descriptor binds actual CSV/binary digests and SDK/chip/settings.
Checked partitions use their own image layout or an explicitly selected layout
image; raw data requires a layout image. Cross-config compatibility proofs verify
actual native output or non-OS flash/layout/security constraints without a CSV
resource requirement or copied table. Checks do not add compiler/link dependencies. Schema-5 placement evidence
and compatibility bindings are revalidated during packaging. See
[publication ownership](0013-label-based-image-entry.md).

## Flash Package Contract

`esp_idf_package(partitions=..., output_dir=...)` consumes nonempty checked
partitions with the same SDK/chip. Actual resolved
descriptors and table binary hashes must also match across configurations. The
acyclic graph is package -> partitions -> images/configurations -> native producer -> declared CSV.
No stage discovers reverse dependencies or reads generated settings during analysis.

The primary table BIN is included exactly once as partition_table.bin. Applications,
bootloader and ordinary data are explicit checked partitions. Native publication
artifacts come from all participating configuration providers, independently of
partition order. Native flash registrations supply artifact bindings and placement
metadata. The shared producer index captures their custom-command closures; a small
SDK policy adapter supplies semantic roles and validation requirements. Both SDK
registration names `partition-table` and `partition_table` identify the primary
layout, which is emitted once and never treated as an auxiliary data partition. Application
and bootloader boundaries retain the existing Bazel image outputs. Neither their
native compiler/linker builds nor hardware targets are imported. The common native executor runs it
with worker-selected tools and complete source/script inputs. No erased-byte
algorithm is implemented in publication code.

A demand-driven publication tree contains a schema-2 index and actual native
outputs. An absent target produces an empty index, never a placeholder binary.
Independently projected producer actions do not take whole models or unrelated
configuration support as inputs. Package assembly validates each native artifact
against its matching layout, required partition type/subtype, offset, bounded or
exact size and encryption policy. The OTA role requires data/ota and exact size. Equal native artifacts deduplicate; conflicting bytes/metadata or an explicit
entry at their destination fail. Native build-relative paths are published below
native/, while explicit BIN/ELF/map names follow their partition target. A single
OTA partition is published through a package with the same table/native artifact
contract. OTA delivery consumes its application BIN, not the flash manifest.

The package revalidates all evidence and table bytes. Duplicate physical placements,
conflicting primary aliases, reserved/colliding names, traversal, overlap and
unsupported encrypted publication fail. Manifest serialization is canonical and
independent of partition order. All referenced files are package outputs/runfiles.
Complete selected tools/runtime remain build inputs. Only the module-owned
`@<sdk>//tools:flash` command combines package files with a local operator runtime;
its label flags select those dependencies without consumer BUILD flash rules.
See [ADR 0012](0012-operator-local-flashing.md).

## Cache Boundaries

Native source-body edits rerun canonical source indexing. Equal membership and
directives preserve planning; bodies preserve configuration when absent from its
inputs. Unchanged unit recipes,
input sets and paths preserve unrelated object actions. SDK/import edits can rerun
CMake; equal projected recipes and inputs still permit object reuse. Inactive
branches remain source-index inputs but generate no compiler/archive actions.

A compile action is one cache unit and an archive action another. Conservative
include scopes can invalidate additional preprocess/direct actions; macro-computed includes retain
the complete applicable scope. Literal textual includes preserve arbitrary suffixes
and relative edges. Merely emitting a depfile does not prune an action's inputs.
Complete selected runtime/tool changes can invalidate all consuming actions.

Different image/configuration labels retain separate output trees; equal SDKs,
defaults or source bodies do not automatically share objects across those owners.
Link-stage recipe execution is part of its link action. Image conversion excludes
CSV contents and unrelated model fields; changed image arguments or ELF invalidate conversion. Context-bound table generation consumes the real CSV. Checks/packages consume its
table-bound evidence, and image bindings must retain that exact CSV File. Check/package output directories affect publication;
source bytes matter even when query keys match. No persistent compiler subcache is
used to simulate Bazel object reuse.

## Alternatives And Consequences

An all-in-one configure/build/package action would hide more stage reuse and checked
artifact boundaries. Ordinary per-source analysis actions require earlier source discovery.
Action templates instead expand a declared plan tree during execution, preserving
direct compiler invocation and strict artifacts. This uses an experimental Bazel
API with narrower template-context facilities, not a second analysis pass. ELF-only output-group requests do not reach conversion or packaging.

## Validation And Limits

Analysis tests check provider requirements, independent default/Kconfig inputs, action inputs,
ELF-only reachability and conversion independence from the CSV. Unit tests
cover size failures, partition selection, relative manifest offsets, both image
roles, ordered link recipes, object member names, GNU response/JSON command
equivalence, lazy process imports, runtime error ordering and archive-index relocation.
Real SDK tests establish actual compilation/linking and package behavior.

Measure unchanged, source edit/return and clean-output cache replay separately.
Action graphs omit input bytes and do not measure cache hits. Disk-cache replay does
not establish remote transport, another worker's execution or device behavior.
