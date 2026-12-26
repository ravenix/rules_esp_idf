# Python runtimes and execution

[Documentation](../../README.md) · [Topic index](../esp-idf-build.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Execution Platforms And SDK-Owned Python

Repository acquisition and live dependency resolution run locally. BUILD selects the
firmware chip and CMake lifecycle. Each productive action resolves its SDK execution
toolchain, including compiler/CMake/Ninja and matching hermetic Python, on the Bazel
execution platform. Target transitions never choose a worker.

`execution_hosts` lists SDK tools.json host variants, not remote executor names.
Local host normalization is confined to repository acquisition. Standard @platforms
OS/CPU constraints perform execution matching; explicit ARM32 ABI and host-runtime
constraints describe additional compatibility requirements. Linux toolchains declare
the supported glibc >=2.28 contract; macOS declares >=11.0. Those defaults are
prerequisites, not machine detection. Platforms declaring musl or older macOS do not
match. Native local snapshots may require newer libraries; actual WHEEL validation
still runs at startup. The local operator inherits @platforms//host:host, with only
two explicit ARM32 ABI variants.

The SDK extension emits the internal `@esp_idf_sdks//:sdks.json` bridge. Its
schema-1 payload contains only direct canonical SDK anchors and execution-host sets,
sorted deterministically. Duplicate SDKs/hosts, invalid anchors and unknown fields
fail. Empty host sets retain source-only declarations. The bridge reads no SDK
files, interpreter artifacts, runtime installations or locks. It carries neither
Python policy nor resolved tool inventories. `local` is resolved by the execution
extension, which rejects conflicts with an equivalent explicit host.

The separate execution extension reads this bridge and then the selected SDK
metadata and inventories, avoiding a same-extension cycle. It shares physical
archives by full hash/host/layout and keeps payload inspection and semantic bindings
separate. Toolchain registration emits labels without reading installed runtimes;
the SDK source facade does not load host/registration implementation. All host
variants must satisfy the complete inspected machine/ABI/libc contract. Bridge
changes can repeat shared extension evaluation and broaden analysis; unchanged
physical specs retain their materialization boundary. Each action consumes only its
own runtime/toolset. Cross-host analysis is not execution, cache-hit or hardware
evidence. See [ADR 0010](../../adr/0010-host-and-execution-platforms.md).

### Dependency Resolution And Materialization

Each SDK owns a selected Python major/minor and a complete generated dependency
snapshot. Each `ESP_IDF_CONSTRAINTS` record declares its Python version and
constraints URL. Series 5.0, 5.1 and 5.2 select 3.10; 5.3, 5.4, 5.5, 6.0 and 6.1
select 3.12. Host-interpreter Labels are derived from the versions using the
repositories explicitly imported by this module, not repeated in catalog records.
Selection reads the actual SDK metadata lazily, including for local sources.
Changing compatibility choices requires separate SDK/package evidence. The SDK
checker validates the actual interpreter; its minimum is not a complete package
compatibility matrix.

MODULE statically requests Python 3.10 and 3.12 through the public rules_python
extension and imports their host repositories. Python 3.12 is independently required
by reviewed bootstrap dependencies. The standalone default is 3.12; dependency
modules cannot set a consumer's default. SDK tools explicitly request their checked
version on the selected worker. Declaring a version does not eagerly download it,
and rules_python remains the sole interpreter registration authority.
Static checks keep catalog requirements, MODULE imports and the 3.10/3.12 runtime
unit matrix consistent.

For normal use, SDK declarations suffice. An SDK's optional `python_version`
overrides its catalog series version. Unknown local SDK series require an explicit
version. Version alone uses a statically available host binding; there is no global
SDK Python configuration, series override or default fallback.

For a version outside those bindings, provision it through rules_python and pass
its host Label explicitly on the SDK. The Label retains the declaring module's
repository mapping. The matching BUILD toolchain must also be available:

```starlark
python = use_extension("@rules_python//python/extensions:python.bzl", "python")
python.toolchain(python_version = "3.12", is_default = True)
python.toolchain(python_version = "3.13")
use_repo(python, sdk_python = "python_3_13_host")
idf = use_extension("@rules_esp_idf//esp_idf:extensions.bzl", "esp_idf")
idf.sdk(
    name = "custom_sdk",
    version = "6.1",
    python_version = "3.13",
    python_interpreter = "@sdk_python//:python",
)
use_repo(idf, "custom_sdk")
```

A complete SDK pair takes precedence over the catalog. Partial pairs and malformed
versions fail; version-only requests without a static binding fail with a request
for an explicit interpreter and matching BUILD toolchain. All selections must pass
the SDK checker and constrained package resolver. An explicit binding for one SDK
does not replace another SDK's host binding.

This example illustrates configuration, not SDK compatibility certification.
Repository processes need concrete host files before BUILD analysis; they cannot
resolve `ctx.toolchains` or use an interpreter produced by a BUILD action.
rules_python registers requested interpreters through its own hub. The generated
SDK action tools are standard py_binary targets selecting the checked version
through normal toolchain resolution. Unix uses the script bootstrap with explicit
interpreter arguments; Windows uses upstream's native launcher/bootstrap. Both
set no-user-site/no-bytecode environment flags and use the actual worker's declared
interpreter with complete runfiles.
Worker binaries use the import host for standard launcher construction, while
retaining the worker's target interpreter and execution platform for SDK actions.
This keeps Bazel's packaging helpers independent of a C++ cross-compiler for the
worker. Local SDK binaries keep ordinary preparation selection.
A thin SDK binding forwards FilesToRunProvider, lock arguments and provenance;
ordinary and template actions execute that provider without reconstructing Python
import paths. A static checked entry validates the lock/version before dispatch. A custom BUILD
toolchain alone does not alter the earlier repository binding. Root registrations
retain priority, and execution-platform registration belongs to the consumer.

Bootstrap interpreter selection is independent. `python_tools.configure` accepts a
complete interpreter/python_version pair alongside mirror and host configuration.
Root pairs override dependency defaults; partial or ambiguous pairs fail. Compiler
inspection uses this bootstrap through the isolated process adapter and observes
its complete interpreter, parser and script inputs. No interpreter identity enters
the semantic target-payload digest.

The internal graph is explicit binding -> local live resolution -> stable lock and
projections -> hash-bound artifact plans -> independent binary/backend/source
materialization -> runtime. A common isolated process adapter supplies tracked
interpreter/import inputs. uv resolves the SDK requirement/include graph and current
constraints. Pip reports select concrete SDK artifacts; Bazel verifies their SHA-256
downloads. A small public PyPA installer adapter materializes wheels and inventories
all data without resolving dependencies or executing foreign modules.

Only esptool/future source builds are permitted, using the SDK-locked setuptools
backend without dependency downloads. For workers these builds run on the import
host, and both their resulting wheels and the host-selected backend must pass pure
Python filename, metadata and native-library inventory checks. All other packages
require prebuilt wheels selected for the dependency platform. Worker
resolution refreshes the local base and constrains shared versions. Platform-specific
conditional packages may differ. Complete interpreter, scripts, metadata, native
libraries and auxiliary files remain action inputs. Startup validates the snapshot
and compatible wheel tags before SDK work.

Module-owned bootstrap and inspector requirements are fixed independently of SDK
snapshots. Public rules_python compatibility repositories select compatible host
wheels from the index and generate metadata dependencies without a custom
package allowlist. Every active dependency must be in the reviewed inventory;
there is no separate URL JSON or host-suffix table. Fixed test dependencies use a
development-only pip.parse hub for both supported minors. SDK locks remain in
lazy repositories to preserve per-server freshness and stable projections. Their
repository-contents cache can avoid materialization. A missing bootstrap contents
entry can require index/wheel downloads through the compatibility API; Bazel's SDK
artifact download-cache guarantee does not extend to that fallback.

### Index Configuration And Freshness

The SDK's primary mirror applies to uv resolution and pip artifact selection:

```starlark
idf.sdk(name = "image_sdk", version = "6.1",
        package_index = "https://sdk-mirror.example/simple")
```

An optional module-tooling mirror is configured independently:

```starlark
tools = use_extension("@rules_esp_idf//esp_idf:python_tools.bzl", "esp_idf_python_tools")
tools.configure(index_url = "https://tooling-mirror.example/simple")
```

Root tooling configuration overrides dependency defaults. URLs contain no secrets;
ambient pip/uv variables do not choose SDK indexes. A new server refreshes selected
live constraints and package resolution; tracked inputs can also invalidate them
within one server. This is demand-driven freshness, not action-time polling. Errors
fail instead of reusing stale snapshots. Equal locks and implementations permit
stable downstream reuse. See [ADR 0005](../../adr/0005-live-python-resolution.md).

A restarted server must refresh the selected resolution even with populated
artifact caches. Only successful resolution can produce an equal lock and permit
stable-snapshot reuse; the failure branch never selects an old resolved set.

```mermaid
sequenceDiagram
  participant B as Bazel command
  participant L as Live resolver
  participant I as Constraints and index
  participant S as Stable snapshot
  B->>L: First selected access after server restart
  L->>I: Read current constraints and refresh package index
  alt Resolution fails
    I-->>L: Unavailable or incompatible inputs
    L-->>B: Fail without old-lock fallback
  else Resolution succeeds
    I-->>L: Current constrained package set
    L->>S: Canonical lock and artifact plan
    S-->>B: Reuse equal snapshot or materialize changed inputs
  end
```

### Package And Local Operator Ownership

Packages retain SDK/release/Python provenance without operator dependencies.
`@image_sdk//tools:flash` binds its SDK and local runtime directly, checks package
provenance, and merges only that command's complete runfiles. The SDK source
`:sdk` has no operator edge, including in unconfigured source queries. Shared
helpers own launcher/runfiles/environment mechanics; each command declares its own
capabilities and settings. Adding a command does not alter existing image or
command dependencies. The execution declaration bridge supplies worker toolchain
provisioning independently of local commands.

### Release Selection And Local Sources

Each `idf.sdk` requires a unique `name` and accepts one of these modes:

| Inputs | Result |
| --- | --- |
| Neither version nor source labels | Error: explicit selection required |
| `version` only | Exact catalog release, with optional `v` prefix |
| `source` and `constraints` labels | Referenced SDK and constraints, without SDK/constraints downloads |

`version` and source labels are mutually exclusive. Both labels must be supplied
together. Unknown releases list the available versions. ESP-IDF majors 5 and 6 are accepted;
new releases require reviewed catalog entries and compatibility checks.
The catalog includes published stable, patch and beta/RC releases in the 5.0–5.5
and 6.0–6.1 series. Each release uses a full archive with submodules. Constraints
use a moving URL per major/minor series; current bytes feed live resolution; a missing
series mapping fails without fallback. Equivalent X.Y and X.Y.0 selectors use one
catalog entry. Branch names and `latest` are not version selectors.
Version ordering compares numeric major/minor/patch, then beta, rc and final,
then the numeric prerelease counter. Thus 6.1-beta1 is newer than 6.0.3.
There is no implicit consumer SDK. The module's test SDK is development-only.
All source modes provide the same descriptors; duplicate instance names and their
generated source/constraints repository collisions fail.

For local SDK sources, both attributes accept single-file labels. `source` must point
to the SDK root's `Kconfig`; its parent directory is the SDK root. `constraints`
points to the actual corresponding constraints file. For example:

```starlark
idf.sdk(
    name = "esp_idf",
    source = "@local_esp_idf//:Kconfig",
    constraints = "//constraints:espidf.constraints.v6.0.txt",
)
```

A checkout inside the workspace can instead use `source = "//vendor/esp-idf:Kconfig"`.
For an external checkout, make it visible to Bazel in the root MODULE:

```starlark
local_repository = use_repo_rule(
    "@bazel_tools//tools/build_defs/repo:local.bzl",
    "local_repository",
)
local_repository(name = "local_esp_idf", path = "/opt/esp/esp-idf")
```

The checkout needs a repository marker (`REPO.bazel`, which may be empty) and a
root `BUILD.bazel` exporting the anchor:

```starlark
exports_files(["Kconfig"], visibility = ["//visibility:public"])
```

Export the constraints file from its own package as well. Labels must resolve to
source files available during repository setup, not build-generated outputs or
filegroups. The caller supplies the matching constraints; compatibility is checked
by the subsequent Python resolution and SDK checks.

The SDK wrapper validates the required structure and numeric version from
`tools/cmake/version.cmake`, tracks changes to the SDK tree and constraints, and
writes its own Bazel metadata without modifying the original SDK. Its `tools/cmake`
directory contains individually linked entries so upstream writes response files
into the import build directory. A recognized
release in `version.txt` must agree with the numeric metadata. Custom development
revision strings remain available through the preserved `version.txt`; descriptors
use the numeric version plus `-local` when no exact release can be identified.
Internal metadata records whether sources came from the catalog or labels and
retains original provenance. Every instance exposes the same semantic SDK facade.
BUILD consumers access its matching constraints through `@<sdk>//:constraints`.

`rules_esp_idf` registers no SDK/constraints downloads in label mode. A referenced
repository may have its own download policy. Compiler, Python and package provisioning
remain separate and may still access the network.

Catalog release entries contain `url` and `integrity` for the immutable full SDK
archive. The prefix derives from `esp-idf-<normalized-version>`. A separate series
table supplies the moving constraints URL. A local non-reproducible repository
fetches current constraints and records their observed digest; these bytes feed
live SDK resolution. The rules module stores no constraints file or fixed integrity.
To add a release, verify its official asset digest/layout, select its correct
constraints series and validate its tool metadata and Python compatibility. SDK
archive mismatches fail; custom source/constraints selections use paired labels.

The separate public `esp_idf_tools.toolset` extension exports a schema-2 selection
request through `@<selection>//:request`, using an explicit SDK anchor/chip/host and
optional exact per-tool versions. It is an inspection/selection API, not an
executable distribution or an SDK tag attachment. `idf.sdk` accepts no toolset,
compiler/CMake/Ninja file override or versions attribute.

The execution extension derives candidate chip toolsets from its source toolchain/SoC
metadata and the compiler targets declared in its tool manifest. Preview source
stubs without a compiler do not create toolsets. A configured SDK provider selects
the BUILD chip's bindings. Physical
archives share by full hash/host/layout. Compiler inspection/compatibility remains separate from physical extraction.
The registry's chip-selectable tool bindings do not materialize compilers for
unselected chips merely to generate runtime metadata.

Tool selection interprets manifest versions 1, 2 and 3, ordered platform overrides,
all/any target-host records, recommended versions and export layouts. Only CMake,
Ninja and the chip's main GCC are build roles; always-installed developer/debugger/
ULP tools do not become automatic dependencies. Missing/ambiguous/unsupported roles
fail. Xtensa archives can contain several executable prefixes. The backend supports
SDK-described RISC-V/Xtensa with a compatible v1/v2 adapter; downloadability is not
image validation. Configure-owned response/specs files are portable artifacts in
the support tree and real compile/link inputs. Recognize newlib/Picolibc layouts.

The normative [live-resolution contract](../../adr/0005-live-python-resolution.md)
specifies per-server reuse, clean inputs, a hash-pinned metadata backend with
automatic build isolation disabled,
network-failure behavior and the separate content-cacheable snapshot. In particular,
`--lockfile_mode=error` does not freeze resolution, and failures never silently use
a previous package set.

Python initialization follows the SDK-owned repository graph described above.
Complete interpreter/package inputs, live refresh and runtime startup validation
apply equally to repository imports and BUILD actions. No consumer initialization
files are required.

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)

### Specific related detail

- [Live resolution and stable snapshots](../../adr/0005-live-python-resolution.md)
- [Execution-role identities](../../adr/0011-execution-tool-cache-boundaries.md)
- [Provisioning tests](../../testing/repositories.md)
