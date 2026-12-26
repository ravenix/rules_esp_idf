# Cache layers and configuration boundaries

[Documentation](../../README.md) · [Topic index](../esp-idf-cache-audit.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Scope

This reference describes reusable work, invalidation boundaries and the evidence
needed to verify them. Architecture contracts live in the [ADRs](../../adr/README.md);
commands and matrix coverage live in [Testing](../../testing.md). Generated graphs,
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

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)
