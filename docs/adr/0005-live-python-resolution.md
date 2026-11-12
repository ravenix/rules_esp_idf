# ADR 0005: SDK-Owned Python With Public rules_python Runtimes

## Status

Accepted. rules_python owns interpreter distributions, Python package targets,
launchers, runfiles and import initialization. rules_esp_idf owns SDK compatibility,
live resolution, stable package snapshots and provenance validation. Consumers
select SDKs; they need no SDK pip hub or runtime initialization command.

## Dependency And Interpreter Ownership

The module requires rules_python 2.5.0 or newer through Bazel Central Registry.
Its ordinary `bazel_dep` uses the reviewed release archive and registry MODULE
version patch. Consumers do not copy an archive override from this module.
Independent examples and generated consumers use the same registry dependency
policy. This module dependency supplies public interpreter/packaging machinery;
it does not freeze the selected SDK's live constraints or package snapshot.

MODULE requests Python 3.10 and 3.12 and imports their concrete
`python_3_10_host` and `python_3_12_host` bindings. The standalone default is 3.12;
a dependency cannot set a consuming root's ordinary Python default. Unrequested
interpreter distributions remain lazy. Registering Python candidates does not
select an SDK runtime.

Each `ESP_IDF_CONSTRAINTS` entry pairs its moving series constraints URL with an
explicit Python major/minor: SDK 5.0–5.2 select 3.10 and 5.3–6.1 select 3.12.
Every cataloged release requires a complete series entry. SDK/package evidence is
required to change this policy. Interpreter labels derive from the statically
imported version bindings, without a second label table in the release catalog.
Bootstrap tooling independently requires Python 3.12.

An SDK may select `python_version`. Its lazy selection repository reads the actual
release descriptor, including for local SDKs. Local selections directly observe
the original `tools/cmake/version.cmake` as well as the generated descriptor, so
a mutable series change invalidates interpreter selection even when generated
facades are cached. This observation has no interpreter-installation edge and adds
no local-source dependency to immutable catalog SDKs. An unknown series requires an
explicit version. A version without an interpreter requires an existing static
host binding; another version requires a complete `python_version` and
`python_interpreter` pair plus matching BUILD toolchains. Root labels preserve
Bazel repository mappings. Missing bindings, partial pairs and malformed versions
fail without fallback. `selection.json` contains only the chosen interpreter label
and version; unrelated mappings, locks and interpreter files do not enter that
projection or physical SDK extraction.

Repository callbacks need a concrete host interpreter, not an analysis-time
toolchain or BUILD-produced executable. They validate its actual major/minor and
execute the SDK's Python-version checker. The checker's minimum-version result does
not establish package or upper-version compatibility: requirements and constraints
must also resolve. BUILD toolchain customization does not rebind repository Python.
Local and worker runtimes use the same checked minor and their own distributions.

## Package Boundaries

Fixed development packages use one module-specific, development-only public
`pip.parse` hub. Python 3.10 and 3.12 share reviewed hash-pinned requirements while
the hub selects matching wheel ABIs. Jinja2's MarkupSafe dependency follows wheel
metadata. These packages do not enter consumer modules or production SDK snapshots;
there are no test-owned wheel repositories or dependency allowlists.

Repository bootstrap and compiler inspection use separate reviewed inventories.
The public `whl_library` compatibility macro selects host-compatible wheels with
hash checks, binary-only downloads and isolated pip configuration. Native dependency
metadata uses `esp_python_tool_{name}` repositories without a custom `config_load`.
Inventories include every active transitive requirement; missing dependencies fail.
Inspector packages are separate from BUILD image packages. A complete root
`python_tools.configure` interpreter/version pair overrides dependency bootstrap
defaults; partial or ambiguous pairs fail. Root host and mirror policy remain
explicit. The isolated process adapter observes complete interpreter distributions,
scripts and declared import roots and discards inherited Python, pip and uv policy.

SDK packages follow the selected SDK requirements, current constraints and Python
compatibility. Their locks are lazy repository outputs. A declaration-time pip hub
cannot read those generated locks without crossing the live-resolution boundary;
it also does not implement source-backend projection or independent worker snapshots.
The SDK-specific acquisition adapters therefore use public uv/pip protocols and
public PyPA installer APIs. They do not call rules_python private extractors.

The native rules_python uv extension accepts configuration from the root or
rules_python itself. Dependency-owned declarations cannot use it to provision a
repository executable for arbitrary consumers, and BUILD toolchain outputs cannot
run in repository callbacks. Bootstrap uses the reviewed uv wheel. The public
resolver API accepts an explicitly declared concrete override. Adding rules_uv
would not eliminate SDK policy, the live barrier or artifact installation.

## Live Resolution And Stable Materialization

Declaration creates repositories without reading locks or installations. The local
resolver reads the complete SDK requirements/include graph, version checker and
current constraints. uv resolves with upgrade and hash generation. Its lock contains
neither checkout paths nor ambient index policy. A new Bazel server reevaluates
selected local resolution and moving constraints; tracked input changes also cause
reevaluation within one server. This is demand-time freshness, not polling. Failed
resolution or acquisition is fatal; warm caches provide no offline fallback.

Stable repositories serialize the full lock and separate binary, setuptools-backend
and permitted-source projections. `python_requirements.bzl` owns parsing and version
projection without loading bootstrap acquisition. Pip's public report protocol
selects exact artifact URLs, filenames and SHA-256 values; Bazel downloads SDK
artifacts by hash. Binary installation and source builds have separate implementation
dependencies. esptool/future source builds use the SDK-locked setuptools backend
without index access or dependency builds. These permitted source packages build on
the import host for local and worker snapshots. A worker accepts their results only
when the wheel filename and metadata declare a pure Python, platform-independent
wheel and its inventory contains no native libraries. Its pinned build backend is
also selected for the import host and checked for platform independence before use
in the worker runtime. Other packages require prebuilt wheels selected for their
dependency platform; host-native build results cannot cross this boundary.

`python_install.py` materializes already selected wheels through PyPA installer
and inventories every installed file. It resolves no dependencies and executes no
wheel modules. A repository callback cannot invoke another public repository rule;
using a private extractor or reading all live locks in an extension would violate
the supported API or lazy cache boundary. Repository and BUILD imports share the
installed package roots. Each runtime entry explicitly visits live resolution
before validating stable materialization, including with warm contents caches.

Bootstrap compatibility downloads can revisit their index and wheel bytes when
repository-contents entries are absent; Bazel blob-download reuse is not promised
for that public compatibility path. SDK artifacts retain their separate hash-bound
Bazel-download boundary. Source-wheel byte reproducibility and offline resolution
are not guaranteed.

## Standard Executables And SDK Bindings

Each SDK runtime declares ordinary `py_binary` tools with its checked minor,
complete package dependencies and static `checked_entry.py`. Ordinary invocations
resolve the declared lock through runfiles; image actions supply its declared File
path. The entry checks installed versions and WHEEL compatibility before dispatch.
Compile/archive dispatch keeps configuration adapters off its import path. Runtime
repositories do not generate Python entry programs.

`esp_idf_python_action_tool` creates the standard binary and an SDK binding. The
worker binary's construction uses preparation constraints for the import host,
so Bazel's helpers that package its launcher need no C++ cross-compiler for the
worker. The binary
retains its target interpreter and platform; SDK actions still execute on the
selected worker. Local SDK binaries retain ordinary preparation selection.
The binding requires a declared interpreter through public `PyRuntimeInfo`, retains
release/dependency-host provenance, lock and argument prefix, and forwards
`DefaultInfo.files_to_run`. rules_python owns interpreter/import setup. Actions
neither reconstruct `PyInfo.imports` nor supply their own `PYTHONPATH`. Stamping is
disabled so volatile workspace status cannot enter runtime tool inputs.

Unix uses script bootstrap with `-B` and `-s`. Windows uses upstream's native
launcher and enforced `system_python` bootstrap, where upstream ignores interpreter
arguments. Both ordinary binary and action environments set
`PYTHONDONTWRITEBYTECODE` and `PYTHONNOUSERSITE`. Every platform still requires a
declared interpreter. Native launcher prerequisites belong to rules_python.

The binding transition clears active image context, machine/C flags, libc,
private image requests and operator selections. It preserves the selected execution
platform and selects the SDK minor. BUILD chip selection remains, so cross-chip
runtime-preparation sharing is not promised. Ordinary actions and compile/archive/
producer templates execute the complete `FilesToRunProvider`; Bazel stages launcher
and runfiles. The lock, complete runtime and native tools remain declared inputs.
Every productive spawn retains `block-network`.

## Workers And Operator Isolation

SDK `execution_hosts` declares available inventory; Bazel chooses the worker.
Foreign resolution refreshes its matching local base before constraining shared
versions. Platform-conditional packages may differ. Host adapters supply explicit
platform/ABI arguments without executing foreign interpreters or package modules.
Release and dependency-host checks reject mixed provenance. Runtime validation
runs in every process without a persistent validation stamp. CPython minor, CPU,
OS and libc remain isolated. Linux workers require glibc 2.28 and macOS workers
11.0 or newer.

The SDK's local flash command uses its own normalized operator runtime and a
standard Python binary. It checks SDK/release/snapshot agreement with the selected
package. Source `:sdk` has no executable dependency. Operator driver files and
port/package selections do not enter image or publication actions.

## Cache Contract

Equal locks and unchanged materializers permit stable downstream reuse. Binary,
backend and source projections preserve their distinct installation boundaries.
Complete package metadata, native extensions, interpreter files, launchers and
runfiles remain inputs; none may be dropped to manufacture a cache hit. A changed
interpreter patch, launcher layout, package or adapter can invalidate every action
using that runtime. A rules_python upgrade promises no continuity of old action keys.

The SDK binding can normalize Factory/OTA preparation while preserving worker,
version and snapshot identity. Each translation unit and archive retains its own
projected recipe and complete input binding. An unchanged build, unrelated metadata
edit, native-source edit, source return and clean-output replay are different cache
experiments. Repository reuse, raw action definitions, executed hits and image
hashes must be reported separately. Unit/static checks alone prove no execution
hit or performance change.

## Validation

Units cover SDK/host/release composition, explicit interpreter bindings and defaults,
version-aware test hubs, complete binary/runfile inputs, static checked-entry
protocols, stable package projections and operator isolation. Runtime checks execute
under Python 3.10 and 3.12, including incompatible CPython wheel ABIs on one worker.
Analysis fixtures use SDK-free providers with distinct SDK identities.

Isolated repository consumers select the reviewed upstream source explicitly and
exercise real live-index refresh, restart, source/backend separation, consumer-default
independence and interpreter contents-cache replay after producer deletion. Executed
action-template tests require per-unit/archive reuse, source edit/return behavior
and clean disk-cache hits. Real SDK tests independently validate CMake/compiler/
launcher compatibility, sandbox policy and restored image hashes. Commands and
matrix limits belong to [Testing](../testing.md). Fixture definitions, normalized
recipes or one passing release do not establish native execution elsewhere, remote
cache transport, cross-worker execution or hardware acceptance.
