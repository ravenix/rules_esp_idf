# ADR 0016: Canonical Build Projections

## Status

Accepted. BUILD actions project metadata before costly planning and linking. All required original Files remain bound
at the stage that reads them. No persistent dependency cache is introduced.

## Planning Boundary

Generator planning reads the configuration/model and selection-only declarations;
native source bodies and compile options do not describe producer selection.
Expanded producer actions retain their original complete source/tool bindings.

`EspIdfSdkSourceIndex` consumes the complete declared SDK/import inventories
independently of the configuration model and native source bodies. Its canonical
records are reused across source/configuration edits within the same image owner.
`EspIdfSourceIndex` combines this immutable metadata with native File inventories,
configuration and generated trees, reusing configuration-owned support records.
It publishes sorted file/directory/native membership and lexical include records.
The merge validates complete SDK records and never rereads unbound SDK bodies.
Empty declared directories and regular File parents preserve negative searches.
`EspIdfCompilePlan` consumes the model and this index, not original bodies. Its
closed lexical reader rejects missing records rather than reading undeclared
sources. Body changes without directive/membership changes preserve planning.

Input sets are factored by identical membership across units. Each distinct File
has one marker, and each unit binds the union of its disjoint groups. Factoring
preserves the complete compiler input union, including macro include fallback,
forced includes and arbitrary-suffix text/assembler data. Membership markers and
canonical recipes expose selection to Starlark without decoding JSON in callbacks.

## Compiler Boundary

`EspIdfCompile` compiles original sources with the complete bounded declared
source/header/configuration union. Forced and macro includes retain conservative
bindings. The SDK's `MBEDTLS_CONFIG_FILE` and
`TF_PSA_CRYPTO_USER_CONFIG_FILE` APIs bind exact declared SDK header operands and
their indexed include closure, including headers outside every include directory.
Projected per-unit markers pass these File operands to the existing compiler
worker. The worker resolves them in its own execroot, preserving the SDK's
absolute-header lookup semantics without widening include search paths, changing
scalar macros, copying sources or reading recipes during action expansion.
Portable recipes/responses retain lexical paths; JSON and response adapters apply
the same worker transformation. No filesystem discovery or whole-SDK fallback is
introduced. Separate definition/search contexts cannot share these extra bindings.
A changed `sdkconfig.h` therefore invalidates its consuming units even
when a definition is unused; this is an explicit remaining cache limit.

GCC dependency/configuration probing is not part of this design. Fewer compiler
starts alone do not justify extra preprocessing, classification barriers,
private filesystem preparation or version-dependent specs capabilities. Whole-SDK
experiments established no wall-time advantage for that additional machinery.
Compiling preprocessed `.i`/`.ii` text also loses macro provenance and can change
`-Werror` diagnostics. Keep original-source compilation and ordinary Bazel File
bindings without an image opt-in or a persistent compiler cache.

Depfiles alone cannot remove inputs from these templates: the supported
`template_ctx.run` API has no unused-inputs contract. The Bazel 9.0.2 baseline
also precludes newer dynamic subdirectory APIs. A future alternative requires
representative end-to-end timing and a complete explicit-input correctness proof.
Templates create no labels.

## Native Archive Member Identity

SDK linker scripts can select members by their CMake names, for example
`*libmain.a:esp_tee_panic.c*`. CMake's declared Ninja archive inputs supply exact,
ordered member basenames. SDK/imported archive recipes retain that identity;
compiled object paths and per-unit compiler actions keep their existing names.
Module-native archives retain their existing naming protocol.

Projected markers bind ordered native names to the same declared object Files.
The existing archive worker creates archive-local copies with those basenames,
then invokes the selected SDK archiver. Fresh deterministic quick append plus a
symbol index preserves duplicate basenames and native member order. Copies live
only for that archive action; there are no shared aliases, input metadata changes,
SDK mutations, persistent caches or new target labels. The cost is proportional
to the affected archive's members and occurs only on an archive cache miss.
SDK linker scripts remain unchanged, including their IRAM/DRAM placement rules.

## Link And Conversion Boundary

A separate lexical linker-reference index prevents ordinary native body bytes
from identifying link work. `EspIdfLinkPlan` projects the actual link profile,
archive index and native File selection. Link preprocessing follows literal CPP
edges; GNU ld INCLUDE binds every matching declared candidate, without filename
suffix assumptions. Active fragments, external archives and ordinary additional
linker inputs remain explicit. Dynamic/missing references, opaque filesystem
commands or user options outside the supported subset retain all native
Files. Library flags bind every matching declared library; search directories
retain their declared native contents. GNU LTO compilation or selected GNU LTO
archives retain all native inputs for deferred assembler/file reads. Opaque
compiler responses/specs/plugins and driver wrappers preserve that fallback too. SDK/import/configuration/resource inventories remain complete link inputs.

`EspIdfLink` expands from the plan tree, executes existing script preprocessing,
ldgen and linking, and emits ELF/map children. `EspIdfLinkOutputs` preserves public
regular ELF/map Files; the supported API only declares children inside output
trees. Linker producers remain internal substeps, not independently cached actions.
Image conversion reads its own argument recipe and ELF, excluding unrelated model
fields. Configuration changes may still rerun linking through actual config Files.

## Tool Roles And Remaining Limits

The compiler/archive entry declares only compiler adapters and their common
runtime guard, retaining the exact same interpreter, complete SDK package roots,
lock/release/host agreement and worker validation. Compiler distributions and SDK
extra tools remain complete; CMake/Ninja belong to configuration/generator roles.
No wheel data, ABI/libc boundary or live resolution is pruned or frozen.

Opaque imported CMake can read raw defaults/resource Files. Their comments cannot
be silently canonicalized under the existing API. Defaults comments can therefore
repeat Configure even when all downstream bytes match. Shared object pools across
image owners require a separate ownership design. These limits are deliberate;
measured validation and remaining matrix coverage belong in [Testing](../testing.md).
All productive actions/templates retain the BUILD-only `block-network` policy.
