# ADR 0007: SDK Selection And Owned Tool Inventories

## Status

Accepted. Immutable SDK assets, moving Python constraints and SDK-owned executable
inventories are distinct inputs.

## SDK Selection

Every idf.sdk requires an independent name and either an exact catalog version or
paired source/constraints labels. The source anchor is Kconfig in an existing SDK
root. Missing selections, mixed modes, duplicate names and generated-name collisions
fail explicitly. Versions accept optional v, numeric 5.x/6.x releases and beta/rc
suffixes; equivalent initial X.Y/X.Y.0 releases select one catalog entry. Branches
and latest are not selectors. There is no process-global default SDK or chip.

ESP_IDF_RELEASES records url and integrity for full upstream archives containing
submodules. Downloaded tools/cmake/version.cmake must match the selected version.
Integrity mismatches fail; the rules never accept changed release bytes implicitly.
Physical source extraction has no compiler, runtime, image or CMake configuration
inputs. The sources repository exposes original files; the semantic SDK facade
provides identity/component/command targets. Its source target has no Python edge. Local SDK views observe the declared tree, preserve revision metadata and
never modify the original checkout.

ESP_IDF_CONSTRAINTS records an upstream URL and Python major/minor requirement
for every supported SDK series, without a fixed constraints integrity. Host Labels
are derived from the versions using the statically imported rules_python repos. Espressif updates these resources independently of immutable SDK assets.
A local, non-reproducible repository downloads current bytes and records the observed
URL/digest. Its contents feed live Python resolution and stable snapshots. Empty or
unavailable constraints fail; no neighboring series or stale-cache fallback exists.
Constraints edits do not alter archive URL, integrity or extraction implementation.
Their callbacks live in constraints.bzl, outside physical source extraction loads;
maintaining moving acquisition cannot invalidate the immutable extraction closure.
Explicit consumer constraints remain tracked file inputs.

## Execution Inventory And Registration

The SDK tag owns execution_hosts, defaulting to ["local"]. Entries are tools.json
host identifiers or the explicit local policy, not remote executor names. Empty
execution_hosts permits source-only use. Duplicate normalized hosts fail rather than
choosing by registration order. BUILD retains chip and CMake lifecycle selection.

The public extension emits a declaration-only sdks.json bridge with resolved SDK
labels and host sets in canonical sorted order. Its pure parser rejects invalid
schemas, unknown fields, non-anchor Labels and duplicate declarations. Empty host
sets preserve source-only use. The bridge reads no SDK files, Python interpreters,
runtime installations or locks and contains no Python policy or resolved inventory. A module-owned internal extension reads it, then SDK descriptors and
SDK tools.json/CMake metadata. This phase separation avoids a same-extension cycle.
The module automatically registers generated SDK execution toolchains. Consumers
need no execution extension, runtime override or manual toolchain initialization.
Development-only SDK tags remain absent when the module is a dependency.
Registration from a dependency MODULE is a supported Bazel operation; root module
registrations retain priority. Execution platforms, executor properties and remote
worker registration belong to the consumer. rules_python registers requested Python
versions centrally; this module performs no duplicate Python registrations.

The SDK extension permits optional imports of source and constraints facades and
maintenance-only internal repositories. It does not publish an incomplete expected
use_repo list that would make bazel mod tidy delete valid optional imports. Component
catalog extensions declare their named direct and development repositories explicitly.

The internal extension derives supported chips and recommended compiler/CMake/Ninja
versions from SDK metadata. Each selected worker requires the complete exact toolset.
Physical distributions are shared by full archive hash, execution host and layout;
inspection and semantic platform bindings remain separate. Additional SDK/host
inventory can broaden metadata evaluation and analysis, but cannot add foreign
runtime Files to a selected action. Toolchain registration emits labels without
reading or installing runtime descriptors.

Bazel selects execution platforms through normal constraints and toolchain
resolution. No target transition or local CPU probe chooses a worker. Explicit
low-level toolset requests remain available through `esp_idf_tools.toolset`,
using `sdk = "@<sdk>//:sdk"`, chip/host and optional exact versions.
`@<selection>//:request` exposes the selection artifact. The extension neither
materializes a second distribution nor overrides normal image toolchain ownership.

## Original Sources And Validation

Each SDK exports <name>_sources with original source File labels for repository-side
consumers and examples. This is its existing extraction, not another archive or
runtime view. Source inventories are explicit inputs, not project discovery. The SDK facade
has no duplicate `:sources` target or original-file aliases.

SDK and manifest acquisition use separate public extensions. Components require
the direct semantic SDK anchor and obtain version, builtins and matching runtime
through a schema/identity-checked private adapter. One SDK descriptor combines
static release provenance and lazy runtime pointers. Moving constraints bytes,
locks and installations stay outside it. Repository aliases resolve normally;
arbitrary BUILD target aliases cannot be followed in MODULE. The physical source
metadata/parser remains outside this adapter's load closure. Merging extensions
would require an additional phase bridge to avoid reading their own generated
repositories, while coupling pinned SDK acquisition to registry/Git freshness.

Selection, generated repository specifications and policy helpers have unit/static
coverage. Real archive downloads, generated toolchain analysis, native SDK execution,
cache replay and hardware access are separate validation levels. Existing measured
fixtures do not certify an unexecuted implementation revision.
