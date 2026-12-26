# Repository, catalog and Python identities

[Documentation](../../README.md) · [Topic index](../esp-idf-cache-audit.md)

Commands use the module root unless a consumer workspace is explicitly specified.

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
See [ADR 0008](../../adr/0008-repository-cache-boundaries.md).

Compiler compatibility is a separate identity: inspected compiler payload,
CPU/ABI flags, release, sysroot and libc contract. Selected physical executables
remain action inputs even when their compatibility identities agree. Inspecting
only a version string or excluding host payload bytes from an action is unsound.
Unselected host inventories must not redefine the selected tool specification.
See [ADR 0011](../../adr/0011-execution-tool-cache-boundaries.md).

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

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)
