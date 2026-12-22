# Agent Instructions

## Scope
- These instructions apply to the whole `rules_esp_idf` repository. Consumer application/service architecture does not apply here.
- Maintain module-owned decisions in `docs/adr/`; keep documentation and examples independent of embedding repositories.
- Develop on `main` at `github.com/ravenix/rules_esp_idf`; keep the module version and `rules_esp_idf` dependency declarations at `0.0.0` until a release is deliberately prepared.

## References
| Need | File |
|---|---|
| Repository layout and public boundary | `docs/reference/repository-structure.md` |
| Architecture decisions | `docs/adr/README.md` |
| Build API and cache boundaries | `docs/reference/esp-idf-build.md` |
| Cache boundaries and limits | `docs/reference/esp-idf-cache-audit.md` |
| Test commands and fixture coverage | `docs/testing.md` |
| Contribution conventions | `CONTRIBUTING.md` |

## Commands
- Agents may execute `bazel build`, `bazel test`, their wrappers and query/cquery/aquery from this module root.
- `bazel run`, flashing and hardware access require explicit task authorization; build/test permission does not authorize them.
- Keep nested Bazel tests in isolated temporary workspaces/output bases; never mutate a consumer checkout or a shared SDK extraction.
- Choose unit/static, repository or real-SDK validation to match the changed contract; distinguish executed checks from declarations and outstanding coverage in `docs/testing.md`.

## Conventions
- Owned module-level functions: `esp_idf_*` / `_esp_idf_*`; classes/providers: `EspIdf*`; module constants: `ESP_IDF_*` / `_ESP_IDF_*`; action mnemonics: `EspIdf*`. Python methods/attributes/parameters use `snake_case`, internal methods `_snake_case`, without a repeated repository prefix. Methods must not shadow stored attributes.
- Preserve foreign APIs, SDK/schema names and framework protocol methods.
- Examples and consumer documentation use only documented public labels/extensions; implementation tests may access private interfaces.
- Follow explicit-input and selection boundaries in `docs/adr/0001-independent-rules-module.md`; never discover undeclared project inputs or guess missing SDK selections.
- Every constant must have a traceable source/derivation and rationale; annotate named constants with adjacent `Origin:` / `Rationale:` comments and explain non-obvious inline values. Prefer deterministic SDK/library-derived values only when declared inputs, selection/phase/cache boundaries and proportional cost are preserved. Keep acquisition pins, wire/API identities and module budgets explicit; see `docs/adr/0017-traceable-constants.md`.
- Prefer Starlark; retain Python for required SDK/runtime adapters and tests. Preserve canonical hashing and serialization.
- All tests, fixtures and diagnostic probes belong in `tests/` and expose `bazel test` entry points.
- Preserve physical extraction/configuration boundaries, complete declared tool/source inputs, live Python resolution, stable snapshots, canonical serialization and machine/ABI/libc isolation. Build configuration and CMake interpretation belong to BUILD actions. Preserve per-unit/archive action templates, stable projected recipes and bounded complete input bindings; action expansion creates no target labels.
- Keep repository-only component discovery/Git entry files outside production importer inputs. All productive spawns and compile/archive templates use the BUILD-only `block-network` policy; preserve live repository resolution and Bazel infrastructure transport. CMake must not initialize submodules or acquire missing sources.
- Preserve worker-selected generator runtimes and operator-local flash isolation; operator inputs must not enter image actions/packages.
- Keep generated outputs, locks, reports, secrets and device identifiers out of version control.
- Never commit WiFi credentials, authentication tokens, private keys or device-specific values from local examples; keep private-repository authentication outside source/configuration files.
- Update affected documentation when contracts, architecture or workflows change; update `docs/reference/repository-structure.md` before adding top-level directories.
- Keep ADRs and references as a coherent account of the implemented architecture, preserving current rationale, error behavior and measured validation limits; development history belongs to Git. See `docs/adr/0014-standalone-maintenance-and-validation.md`.
