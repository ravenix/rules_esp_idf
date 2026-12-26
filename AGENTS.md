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
| ESP-IDF feature status and qualification | `docs/reference/esp-idf-support.md` |
| Contribution conventions | `CONTRIBUTING.md` |
| Documentation structure, detail and diagrams | `docs/adr/0021-documentation-information-architecture.md`, `docs/documentation.md` |

## Commands
- Agents may execute `bazel build`, `bazel test`, their wrappers and query/cquery/aquery from this module root.
- `bazel run`, flashing and hardware access require explicit task authorization; build/test permission does not authorize them.
- Keep nested Bazel tests in isolated temporary workspaces/output bases; never mutate a consumer checkout or a shared SDK extraction.
- Choose unit/static, repository or real-SDK validation to match the changed contract; distinguish executed checks from declarations and outstanding coverage in `docs/testing.md`.
- Maintain feature status in `docs/reference/esp-idf-support.md`. Before promoting a build integration to supported, execute representative native SDK validation for its artifact/configuration and affected cache boundary; record the exact SDK/chip/backend/worker and evidence link. A declared test, host primitive or successful negative test is not a positive native-workflow result. Distinguish unsupported contracts from implemented but unqualified combinations and from hardware/runtime acceptance; preserve current limitations when adding coverage.
- Support all SDK-compatible native ESP chips equally through the same public rules and cache/architecture contracts. Derive chip/compiler eligibility and optional features from the explicitly selected SDK; never use a preferred chip, test inventory or module-owned chip whitelist as the support boundary. Choose representative validation by architecture and changed behavior; exhaustive per-chip testing is not a requirement. Record exact executed coverage and SDK preview/hardware limits without turning those measurements into chip-specific support tiers. See `docs/adr/0009-sdk-derived-machine-toolchains.md`.

## Conventions
- Owned module-level functions: `esp_idf_*` / `_esp_idf_*`; classes/providers: `EspIdf*`; module constants: `ESP_IDF_*` / `_ESP_IDF_*`; action mnemonics: `EspIdf*`. Python methods/attributes/parameters use `snake_case`, internal methods `_snake_case`, without a repeated repository prefix. Methods must not shadow stored attributes.
- Preserve foreign APIs, SDK/schema names and framework protocol methods.
- Examples and consumer documentation use only documented public labels/extensions; implementation tests may access private interfaces.
- Follow explicit-input and selection boundaries in `docs/adr/0001-independent-rules-module.md`; never discover undeclared project inputs or guess missing SDK selections.
- Every constant must have a traceable source/derivation and rationale; annotate named constants with adjacent `Origin:` / `Rationale:` comments and explain non-obvious inline values. Prefer deterministic SDK/library-derived values only when declared inputs, selection/phase/cache boundaries and proportional cost are preserved. Keep acquisition pins, wire/API identities and module budgets explicit; see `docs/adr/0017-traceable-constants.md`.
- Prefer Starlark; retain Python for required SDK/runtime adapters and tests. Preserve canonical hashing and serialization.
- All tests, fixtures and diagnostic probes belong in `tests/` and expose `bazel test` entry points.
- Keep consumer host execution authoritative in native Bazel `cc_test`: use explicit, optional SDK Unity dependencies with separate framework/main ownership; other frameworks remain consumer-owned. Host tests must not build/install dependencies at runtime or acquire hardware. Keep host adapters, profiles, fakes and runtime selection outside firmware configuration/compile/image inputs; shared portable sources compile independently per ABI. Test-local fakes require per-case reset, explicit modeled behavior and negative counterprobes, and must not imply a scheduler, emulator or general SDK compatibility. Qualify supported host workflows with executed original SDK cases, result semantics and cache isolation; document the measured host/SDK and remaining limits. See `docs/adr/0022-bazel-native-host-testing.md`.
- Preserve physical extraction/configuration boundaries, complete declared tool/source inputs, live Python resolution, stable snapshots, canonical serialization and machine/ABI/libc isolation. Build configuration and CMake interpretation belong to BUILD actions. Preserve per-unit/archive action templates, stable projected recipes and bounded complete input bindings; action expansion creates no target labels.
- Keep repository-only component discovery/Git entry files outside production importer inputs. All productive spawns and compile/archive templates use the BUILD-only `block-network` policy; preserve live repository resolution and Bazel infrastructure transport. CMake must not initialize submodules or acquire missing sources.
- Preserve worker-selected generator runtimes and operator-local flash isolation; operator inputs must not enter image actions/packages.
- Keep generated outputs, locks, reports, secrets and device identifiers out of version control.
- Never commit WiFi credentials, authentication tokens, private keys or device-specific values from local examples; keep private-repository authentication outside source/configuration files.
- Update affected documentation when contracts, architecture or workflows change; update `docs/reference/repository-structure.md` before adding top-level directories.
- Keep ADRs and references as a coherent account of the implemented architecture, preserving current rationale, error behavior and measured validation limits; development history belongs to Git. See `docs/adr/0014-standalone-maintenance-and-validation.md`.
- Keep implementation plans, proposed interfaces and rollout checklists out of current reference/architecture documentation. Record the implemented contract and actual unsupported features; use conversation or issue/PR planning for future work. Unimplemented proposals are not current contracts.
- Preserve and expand documentation detail: restructuring must retain every still-valid requirement, rationale, alternative, exclusion, error case, example, command, caveat and measured limit. Move complete material to a canonical topic; an overview or diagram never replaces it. Explain deliberate contract corrections in commits and review content retention against the parent change; permanent checks describe current contracts rather than historical text snapshots.
- Organize documentation by reader task and responsibility, with contextual entry points, bounded thematic pages, related contracts and stable file/section URLs. Indexes explain the current subject and help choose relevant detail through meaningful groups and descriptive links; they do not narrate restructuring, repeat a complete heading tree as link-only sections, or duplicate link labels in tables. Preserve established deep links with explicit anchors beside the relevant current entry when needed, without visible migration/compatibility appendices. Keep ADR rationale, public reference contracts and declared/executed validation evidence distinct and cross-linked. See `docs/adr/0021-documentation-information-architecture.md`.
- Add Mermaid where understanding requires reconstructing a nontrivial relationship, such as interacting dependency paths, feedback, independent ownership or cache/security boundaries, and a visual makes that relationship clearer than the nearby prose, code or table alone. State the reader question it resolves. Place it in the relevant subsection after introducing its concepts; do not add uniform page-level diagram sections, navigation graphics, diagrams of simple lists/sequences, or copies of an existing canonical model. Topic names and document length do not establish need. Preserve full detail, label edge meaning and scope, and maintain each useful diagram with its explanation. Diagram need and placement require editorial review, never a per-page inventory or diagram quota.
- Validate current documentation contracts, internal links/anchors, diagram structure and Mermaid syntax using the documented Bazel entry points; distinguish parser success from semantic review and executed build evidence. Keep documentation tools/tests outside production SDK/runtime/cache inputs and include documentation in standalone distribution checks.
