# ADR 0017: Traceable Constants And Deterministic Derivation

## Status

Accepted. Every constant, including existing constants and non-obvious inline
values, must have an explainable source or derivation and a reason to exist.
Named constants have adjacent `Origin:` and `Rationale:` comments. This applies
to production code, adapters and test fixtures; foreign APIs retain their names.

## Decision

Prefer values from the selected SDK's already declared metadata or an established
format library when that avoids duplicated maintenance at proportionate cost.
Derivation must be deterministic and belong to the phase that already owns the
input. Preserve explicit selection, complete reads, canonical serialization,
physical extraction boundaries and worker/ABI/libc isolation. A new SDK release
must not silently widen capabilities or hide a missing declared source.

Do not scan a consumer checkout, query an ambient SDK/compiler, access the network
from BUILD actions or add per-unit probes merely to replace a constant. A value
missing from an expected SDK interface fails explicitly. Do not guess its value.
Keep acquisition integrity pins fixed: hashing a newly downloaded artifact cannot
establish that it is the reviewed artifact. Keep module schemas, API labels and
deliberate work budgets explicit. Standard wire-format values are not SDK tuning
knobs; a changed ABI requires a deliberate contract change.

Simple literals such as zero-based indexing, an empty collection or a named
command option need no separate constant. Non-obvious byte offsets, bit widths,
limits and compatibility floors need nearby explanation or a named/library value.
Give policy budgets their purpose, units and failure behavior; they have no
pretended upstream derivation. A change to a budget must update both language
implementations and their parity/edge tests where applicable.

## Implemented Sources And Choices

| Family | Source / implemented treatment | Why this boundary |
| --- | --- | --- |
| Partition-table geometry | `components/partition_table/gen_esp32part.py:PARTITION_TABLE_SIZE`, loaded by the existing SDK parser in publication | Uses the same declared SDK Files and BUILD action; rejects absent/invalid geometry without a fallback size |
| Partition type identifiers | SDK `TYPES` validated against schema-3 descriptor IDs; named module mapping replaces anonymous comparisons | Older SDKs omit system types, while descriptors require primary bootloader/table entries. Stable IDs remain explicit; incompatible SDK enums fail |
| ELF types, flags, special indices and field geometry | Existing pyelftools enums/constants/struct layouts | Removes copied numeric enum values without another package or productive action input; frozen fingerprint bytes remain unchanged |
| ELF/ar framing and scalar bit fields | System V gABI, GNU/BSD ar and the module's versioned link-contract framing | Inline comments explain widths/offsets; raw data stays raw, without convenience decoding changing hashes |
| Project/version text capacity | SDK `esp_app_desc_t` fixed 32-byte arrays including NUL | Shared named ABI capacity replaces repeated 31-character limits. No C header parser or compiler probe is justified for this fixed wire field |
| Machine, libc, SDK tool versions/downloads and resolved Kconfig | Existing CMake/File API, inspected compiler payload and SDK `tools.json` | Remain SDK-derived. No chip/version whitelist is added to infer missing selections |
| Compile-prefix flags and seeded CMake capabilities | Explicit metadata/GNU adapter policy in importer/common.py | SDK supplies actual compile flags afterward. SDK pthread satisfies model-only FindThreads; the supported GNU driver supplies the warning capability. Unknown CMake probes still fail |
| CMake computed-default seed | Explicit GNU17/C++17 metadata harness baseline | Does not select actual image dialect; the SDK's captured options do. Target execution and arbitrary try-compile remain forbidden |
| Host names, wheel floors and aliases | SDK platform IDs, Bazel platforms, PEP 513/599/600 and declared worker policy | Cross-system spelling/ABI adapter; wheel floors are not inferred from the current host |
| SDK release integrity, Bazel test binaries and Python tool pins | Exact asset URLs and reviewed upstream checksums/requirements | Acquisition trust anchors remain pinned. Constraint URLs are derived from the explicit series key; Python minor selection remains reviewed bootstrap policy |
| Source/package groups, parser fields and render entry points | Declared module roles, supported SDK schema vocabulary and template Files | Closed supported interfaces; runtime filesystem enumeration cannot safely widen them |
| Schemas, logical tokens, request labels and network policy | Corresponding module writers/readers, BUILD declarations and Bazel execution API | Module contracts, independent of SDK release contents |
| Convergence, traversal, response depth and timeout limits | Explicit module work/output budgets with adjacent explanations | Fail rather than truncate, hang or publish partial metadata. Starlark/Python Kconfig limits share a tested value |
| Template formatting / CMake policy baseline | Sixteen payload bytes per assembly line and CMake 3.22 minimum in the owned harness | Bounded readable output and an explicit tested CMake policy floor; neither describes target hardware or a discovered SDK setting |
| Test constants | Named fixture source, explicit test argument or public label | Synthetic inputs and coverage selections never become production SDK defaults |

No compiler-specs content hash grants a capability. Opaque specs/responses/plugins
keep conservative bindings. Compiler input/configuration probing is absent:
whole-SDK experiments established no end-to-end timing advantage sufficient to
justify its processes, filesystem projection and version-dependent maintenance.
Planning/index/link/image projections in ADR 0016 remain independent of it.

## Validation And Limits

The structure suite checks every named Python/Starlark constant in owned source
files for origin and rationale, excluding generated foreign launcher modules.
It also checks the analysis/runtime Kconfig budget parity. Annotation presence
does not prove an asserted source; reviewers must inspect the source and verify
semantic changes with contract or SDK tests.

Publication units vary SDK table geometry, exercise old/new type inventories and
reject invalid sizes or incompatible wire IDs. Frozen ELF/archive fingerprints
check unchanged canonical compatibility identities after library enum adoption.
SDK-free template/network tests check the retained productive stages and exact
input/cache boundaries. Executed SDK/worker coverage is recorded in
[Testing](../testing.md); documentation and comments do not establish it.
