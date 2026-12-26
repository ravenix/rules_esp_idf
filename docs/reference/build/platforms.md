# Host and worker platform selection

[Documentation](../../README.md) · [Topic index](../esp-idf-build.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Host Platforms

Host selection is explicit. `host = "local"` normalizes the operating system and
architecture running Bazel.
It is independent of `chip`, which selects the ESP image target.

| Host family | Canonical ESP-IDF identifiers |
|-------------|------------------------------|
| Linux | `linux-amd64`, `linux-i686`, `linux-arm64`, `linux-armel`, `linux-armhf` |
| macOS | `macos` (Intel), `macos-arm64` |
| Windows | `win32`, `win64`, `win-arm64` |

The resolver understands these identifiers; a particular SDK/version must supply
all three selected roles (compiler, CMake and Ninja), or selection fails. The SDK's platform overrides select layouts such as
`CMake.app/Contents/bin`. Executable discovery and compiler tool paths preserve
Windows `.exe` suffixes. Windows ARM64 follows ESP-IDF's explicit win64 fallback when a native archive is
absent, requiring OS support for x64 execution. The per-tool `download_host` records
that selection; other architecture fallbacks are not inferred.

Execution bindings and explicit toolset declarations select `host = "local"` or a canonical host identifier.
SDK toolsets derive from that declaration and the BUILD chip. A foreign archive
declaration does not authorize running it locally; action toolchains must select
a matching execution host/runtime.

Linux ARM32 requires explicit `linux-armel` or `linux-armhf` because Bazel OS data
does not describe the floating-point ABI. Select that host on execution bindings, explicit toolsets and Python
resolve tags. Configure the dependency-owned bootstrap through the public extension:

```starlark
python_tools = use_extension("@rules_esp_idf//esp_idf:python_tools.bzl", "esp_idf_python_tools")
python_tools.configure(host = "linux-armhf")
```

The module declares a local bootstrap policy; root configure tags can replace it.
`RULES_ESP_IDF_HOST` is ignored. Register an execution platform with Linux, ARMv7
and the matching module-owned ABI constraint. SDKs without a compatible ARM32 tool
archive cannot use that host through the automatic SDK binding. ARM soft-float also needs an explicit
compatible resolver through `esp_idf_python.resolve(resolver=...)`; rules_python
must provide a compatible interpreter. No host-Python or ambient-SDK search occurs.

uv provisioning uses reviewed, hash-pinned wheels through rules_python. Its native
uv extension accepts root/rules_python configuration only; dependency declarations
cannot guarantee provisioning for consumers. An analysis-generated executable is
not a repository bootstrap artifact. rules_uv is therefore not required. The resolver
runs through a Python launcher with a clean environment rather than a Unix shell
utility. Python snapshots and runtime descriptors record their host; generated
locks and installed package directories must not be reused across hosts.

The metadata importer normalizes Windows drive paths and inspects Windows command
quoting without invoking a shell. Native builds still require the SDK's system
prerequisites and Bazel's supported Windows symlink configuration. A Linux archive
requires its compatible system libraries; the adapter does not imply musl support.

**Validation levels:** fixture queries verify selection/materialization, and cquery
verifies compiler configuration analysis for all ten identifiers. Native builds on
macOS, Windows and non-x86 Linux remain unverified until exercised on those hosts.
Additional execution-platform registrations can select another worker for build
actions; repository provisioning/resolution still runs locally, while CMake is a worker action. See the execution-platform contract
below and ADR 0010.

Run the host checks directly (repository fixtures invoke isolated Bazel queries):

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 tests/unit/host_tools_test.py
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 tests/repositories/tools_manifest_test.py
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 tests/repositories/host_repositories_test.py
```

The latter two create temporary consumers and invoke only query/cquery. Existing
cache regression checks remain applicable. Native execution verification belongs
in platform CI. Agents may execute Bazel build and test; hardware execution requires explicit authorization.

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)

### Specific related detail

- [Target-machine authority](../../adr/0009-sdk-derived-machine-toolchains.md)
- [Host/execution platform contract](../../adr/0010-host-and-execution-platforms.md)
- [Selected Python/execution runtime](python.md)
