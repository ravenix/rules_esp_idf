# ADR 0011: Execution Tool Cache Boundaries

## Status

Accepted. Physical archives, target compatibility and reviewed host inventories
have separate identities.

## Three Compiler Identities

Keep these boundaries distinct:

1. Physical distributions use full selected archive SHA-256, executable host and
   extraction layout. Those real files remain native action tool inputs.
2. Compatibility includes compiler name, exact release, executable prefix,
   target CPU/ABI, inspected GCC version, sysroot prefix, libc and normalized target
   payload digest. SDK names and per-host archive inventories do not identify it.
3. Reviewed inventories retain provenance in requests/descriptors. The selected
   actual download host/hash must match both its inventory entry and the reviewed
   version entry in the original request manifest. Replacing a copied inventory
   and selected hash together cannot bypass that manifest. SDK tool selection
   derives from the selected SDK source/manifest descriptor, including host fallbacks.

Neither matching nominal versions nor removing fields from an otherwise whole
comparison establishes compatibility. Foreign registration and action-time checks
compare the complete contract. Legacy managed requests with nested family.downloads
normalize at the boundary. Compatibility helpers retain a physical-path route
for complete external local descriptors; this does not expose an SDK toolset
override. Foreign bindings require inspected managed data.

## Target Payload Fingerprint

Inspect target sysroots, libc, builtin headers, GCC target archives/objects, specs
and linker scripts without executing a foreign compiler. Exclude host executables
in bin directories and GCC host programs from the target compatibility digest.
They remain physical tool inputs where actually used.

Normalize only archive bookkeeping (timestamps/index offsets), ELF DWARF/debug
sections, compiler comments and local symbols defined only in discarded debug
sections. Preserve executable code, relocations, target attributes, ABI flags,
non-debug symbols and archive member names/order. Keep retained relocation/symbol
relationships valid when discarding debug metadata. Reject malformed/unsupported
object/archive formats instead of approximating a digest or ignoring payload.

This normalization permits host distributions differing in debug metadata to share
a link contract. It does not promise identical debug information, image bytes,
compiler action keys or executed behavior across workers. Changes to target headers,
objects, libc, specs or code must change compatibility; changes confined to host
programs must not alter the target fingerprint.

An ELF object adapter uses public pyelftools `ELFStructs` parsers for file and section
headers from in-memory bytes. It exposes stored content and exact name bytes; a
separate contract object owns debug/symbol normalization and digest framing. A
high-level `ELFFile`/`Section.data()` traversal would decode names, instantiate
section subtypes and decompress stored content or allocate NOBITS zeros. Those
operations do not match this byte-level compatibility contract. Symbol-section/
binding and relocation-symbol scalar readers retain library-defined offsets and
widths for the measured hot loops. Full per-record bit-field/object decoding makes
complete sysroot inspection substantially more expensive; header/section parsing
still delegates to the library. The contract uses generic ELF64 relocation layout,
including for MIPS, instead of introducing architecture-specific reinterpretation.
Only four immutable class/byte-order layouts are memoized per process; source bytes
and digests are never cached across inspections. The module retains bounds checks, ordinary
relocatable-layout restrictions, original section/name bytes, numeric enum values,
section ordering, NOBITS sizes and length-framed v1 hashing. Parser convenience
operations must not decompress or otherwise rewrite retained bytes. Extended
section/symbol indices and thin archives remain unsupported. Archive and target
payload objects separately own ordered member traversal and selected-file/inode
memoization. No compiler is executed to inspect its target payload.

The small GNU/BSD archive reader retains exact names/order and ignores timestamps,
UID/GID/mode and symbol-index bookkeeping. arpy was evaluated as a general parser;
its BSD NUL-name handling, trimming of name suffixes and validation of ignored
metadata do not match this contract. Adapting those semantics would retain much of
the reader while adding a dependency. Generic binary frameworks or host binutils
would add a larger format/tool surface without replacing the normalization policy.

Inspection is a tracked input in a separate payload repository. The reviewed,
hash-pinned pure Python pyelftools wheel comes through public rules_python APIs and
the existing tooling mirror policy. The repository explicitly watches its entire
package root and supplies only that root as its Python import path. Inspector or
parser changes refresh inspection without re-extracting the archive. Neither
physical nor inspection repositories load CMake models. Parser package labels and
versions are not fields of the target-link contract or BUILD runtime snapshot.

## Stable Constraints And Provenance Validation

A semantic-family repository gathers inspected contracts and declares one constraint
per complete compatibility value. A dependent repository declares target platforms.
Bindings select exact contract/constraint/platform values. Equal payloads on different
executable hosts can share targets; different payloads remain separate even under the
same nominal version. Check shortened names against full values and fail on collision.
Adding a contract must not rename existing constraints/platforms.

Compatibility declarations/validation remain outside physical extraction rules'
transitive loads. They do not mirror compiler trees. Editing validation or metadata
generation must not re-extract unchanged archives. Changing only an unselected host
inventory may reevaluate metadata but preserves selected constraints/platforms,
outputs and native definitions. Selected archive changes retain physical invalidation.

## Python Configuration Boundary

Incoming generator-runtime transitions clear active ESP context, machine flags,
C flags, libc and all private image/dependency-collection/testonly request settings.
They preserve execution-platform selection and explicitly select the snapshot's
Python version, independently of the standalone or consumer Python default.
Interpreter minor version and wheel ABI remain isolated alongside OS, CPU and
libc; equal package versions do not make cp310 and cp312 wheels interchangeable.
Preparation normalizes these image settings while retaining worker selection,
Python version and package/runtime snapshot. The BUILD chip setting is not cleared
by this transition; cross-chip preparation sharing is not promised. Factory/OTA
labels and embedded metadata are not explicit runtime-preparation inputs.

The external-network execution policy is a BUILD-only Starlark dependency of ordinary
image actions and compiler/archive templates. It must not enter physical extraction
or payload-inspection loads. It preserves individual action scheduling/cache units;
execution-info changes legitimately change native spawn identity. Disk/remote
lookup identity is a separate boundary and may reuse equal deterministic outputs;
positive network controls therefore disable transport caching. Tool distributions and
complete selected runtimes remain declared; repository-only component acquisition
code is excluded because no image operation executes it.

Image actions use one SDK execution toolchain selection. Its host selects both
the matching compiler/CMake/Ninja toolset and the hermetic Python runtime, so one
action cannot mix executables from different workers. The SDK-owned
`//tools:flash` command binds its own local runtime and retains a separately
normalized import/operator runtime. There is no aggregate operator dependency.
SDK-series version requirements, explicit per-SDK interpreter bindings, live
resolution and package installation belong to the rules module. Normal BUILD
toolchains consume the selected version; repository callbacks require concrete
host labels before analysis. A local runtime entry refreshes resolution before stable repository
validation, independently of package/runtime caching. Binary installation and
SDK-locked source builds have separate dependencies; import and action tools share
installed roots. Repository bootstrap/resolver/installer code remains outside
image runtime preparation. A standard rules_python py_binary owns the selected
interpreter, launcher, import initialization and runfiles. The SDK binding only
adds provenance, a lock argument prefix and the normalization transition. Ordinary
actions and action templates execute its FilesToRunProvider with the complete
binary/package inputs; there is no manually constructed BUILD PYTHONPATH. The
static checked entry validates versions/wheel compatibility before lazy dispatch.
Changing launcher/runfile implementations can invalidate image actions even when
the SDK lock is unchanged.

SDK execution registration emits labels without reading runtime installations.
Standard compiler/archive bindings use a separate compiler-only entry and module
library with the same interpreter, complete SDK packages and lock/release/host
checks. Their tool role excludes CMake/Ninja but retains compiler/binutils and
selected SDK extra tools. Configure/generator modules and templates do not enter
that role. Custom bindings can retain their complete original closure.

Configured action tools require a hermetic interpreter and validate SDK release and
dependency host against the selected binding. There is no executable-only runtime
override. Additional declared runtimes for the selected host can add analysis,
without foreign Files entering an existing action. Package-data and native-library
pruning would require complete evidence for arbitrary runtime reads.

## Verification And Limits

Keep direct binary-inspection tests for host-only changes versus target header/
archive/libc changes, malformed formats, relocation/symbol handling and member order.
Frozen v1 digests cover ELF32/64 in both byte orders, REL/RELA/group references,
NOBITS and vendor section types, plus GNU/BSD and duplicate archive members. They
establish compatibility for those fixtures, not arbitrary parser-version equivalence.
Test complete-contract mismatch rejection, manifest/inventory anti-tampering, hash
collisions and old descriptor normalization. Repository stamp tests cover selection,
inspection and compatibility edits independently of archive byte downloads.

Use actual configured/action records to compare inventory-only changes, multiple
workers, Python preparation variants and runtime isolation. Report raw identities,
input DAGs, configured target counts and artifact reachability separately. Do not
hide first-query setup with an undocumented warmup; retain first and repeated edit
costs. Names and paths affect cache identity; equivalent compatibility values alone do
not establish raw action equality. Unrelated inventory/inspection maintenance must
not re-extract unchanged physical archives. Execution-cache hits require execution evidence;
normalized payload equality or fewer configured variants is not that evidence.
