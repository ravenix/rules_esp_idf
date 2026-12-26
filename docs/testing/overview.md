# Validation responsibilities

[Documentation](../README.md) · [Topic index](../testing.md)

Commands use the module root unless a consumer workspace is explicitly specified.

All permanent tests, fixtures and diagnostics live under `tests/`. Run commands
from the standalone module root. Agents and CI may build, test and query;
`bazel run`, flashing and hardware access require explicit task authorization.
Nested test invocations use isolated temporary workspaces/output bases. They do
not modify an embedding application's checkout or a shared SDK extraction.

## Current Validation Scope

Named unit and SDK-free Starlark analysis suites validate native/direct-import
projects, independent defaults/Kconfig inputs, actual imported metadata, static
image output paths, chip transitions, source catalogs and exact publication
proofs. They check config-owned table sharing, separate layout/compatibility
boundaries, the facade bootloader without application CSV/config outputs, and raw data's
explicit layout requirement. Partitions expose only proofs and original File
handles; packages bind those proofs, including single-partition OTA publication.
Source-selection defaults on a bootloader require no CSV resource; physical and
security mismatches still fail. Unit adapters validate independent SDKCONFIG
preparation and publication of actual native Kconfig outputs against their model.

The independent repository, distribution, Real-SDK and cache-replay suites below
are separate validation scenarios. They are not part of the unit/static validation
of this architecture. Their fixtures are maintained with the public API; executed
cache hits, cold-start behavior, enforced network isolation, native SDK compatibility
and hardware behavior require explicit runs and retained evidence. Existing SDK or
cache results do not validate a different action/input definition.

Test consumers use ordinary rules_python 2.5.0 registry selection. Test-only pip
hubs provide pinned Jinja2/MarkupSafe/packaging; SDK catalog units use the selected
SDK Component Manager with network methods mocked. No consumer copies a Python
archive override. Operator tests mock every hardware write.

The canonical source-index/link projections in ADR 0016 have separate validation
scope. Unit checks cover closed SDK-index merging without access to original SDK
Files, index completeness, stable bodies vs changed directives/membership, exact
factored File unions and arbitrary-suffix linker references with opaque fallbacks.
The SDK-free fixture covers macro includes, forced configuration headers, comment
image reuse, native membership/options, legacy JSON and clean replay. Compilers
retain complete original input unions, including unused configuration definitions.
Optional real GCC launcher tests compare the response-file and JSON paths.

The structure suite enforces adjacent `Origin:` and `Rationale:` annotations for
named Python/Starlark constants in production and test code. This checks coverage,
not the truth of an annotation. It also checks the shared analysis/runtime Kconfig
work budget. Publication tests vary the SDK parser's table size, exercise old/new
type inventories and reject incompatible enum values or invalid geometry. Frozen
ELF/archive fingerprints verify that library-derived enum values preserve the
existing serialized contract. See [ADR 0017](../adr/0017-traceable-constants.md).

## Related contracts

- [Architecture decisions](../adr/README.md)
- [Build reference](../reference/esp-idf-build.md)
- [Cache boundaries](../reference/esp-idf-cache-audit.md)
- [Validation and limitations](../testing.md)
