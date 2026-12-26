# Contributing

The repository is [ravenix/rules_esp_idf](https://github.com/ravenix/rules_esp_idf),
with development on `main` and module version `0.0.0`. Keep that version consistent
in examples and test consumers. A version change and registry submission belong
to an explicitly prepared release. Private Git access uses the developer's or
runner's existing SSH credentials; credentials never belong in source or URLs.

Run commands from the standalone `rules_esp_idf` module root. Use Buildifier for
Starlark/BUILD formatting and lint. [Testing](docs/testing.md) separates small
contracts, repository provisioning, real-SDK execution and distribution validation.
For unit-only work, use the direct Python checks with already available test
dependencies. The aggregate Bazel unit suite can provision SDK Python runtimes;
repository tests can start nested builds. The standalone default is Python 3.12,
with runtime coverage on both module-declared interpreters, 3.10 and 3.12.

## Naming And Implementation Boundaries

Owned module-level functions use `esp_idf_*` / `_esp_idf_*`, classes/providers
`EspIdf*`, module constants `ESP_IDF_*` / `_ESP_IDF_*` and action mnemonics
`EspIdf*`. Python methods, attributes and parameters use ordinary `snake_case`;
internal methods use one leading underscore. A class already supplies its namespace:
`EspIdfTemplates.render()` and `EspIdfCompilePlan.resolve_inputs()` do not repeat
`esp_idf_`. Name methods by their operation and distinguish them from stored data
(`build_profile()` versus `profile`). Preserve foreign SDK/schema identifiers,
protocol methods, serialized operations and public Starlark/CMake names.

Every constant, including inline limits and protocol values, needs a traceable
origin and a reason to remain static. Named constants have adjacent `Origin:` and
`Rationale:` comments. Prefer deterministic derivation from already declared SDK
metadata or established format libraries when it reduces maintenance at a
reasonable cost. Preserve selection, phase/cache boundaries, canonical output
and complete reads; do not discover inputs or run probes on each compiler action.
Keep reviewed acquisition hashes, wire schemas, API labels and explicit module
budgets static with their source/policy and update rule. See
[ADR 0017](docs/adr/0017-traceable-constants.md). The structure suite checks named
constant annotations; semantic correctness still requires review and contract tests.

Starlark owns declarations, providers, transitions and action registration. Python
adapts CMake/Kconfig and SDK execution protocols. Sessions own cohesive operation
state; small domain methods perform ordered phases. Explicit serializers preserve
wire fields, numeric fingerprints and canonical bytes independently of object layout.
CMake/assembly programs belong in whole-document Jinja2 templates, with symmetric
v1/v2 backend macros and `snake_case.<language>.j2` names. Python supplies plain data;
templates own presentation loops and optional blocks. Use StrictUndefined, explicit
CMake quoting, LF/final-newline rules and no persistent template cache. Jinja2 and
MarkupSafe enter the live constrained SDK runtime through the existing resolver. The repository-only
ELF parser is a reviewed hash-pinned tool, independent of SDK runtime snapshots. Repository provisioning must not
configure image. Selection must stay out of physical extraction's load closure;
compatibility inspection must not force unchanged archive re-extraction. Operator
adapters must not enter repository provisioning or image action tool inputs.
Repository-only component discovery/Git CLI files stay outside the production importer.
All productive spawns, including directory-action templates, use the BUILD-only
`block-network` policy. CMake disables SDK downloads/update checks/submodule repair
and rejects manifest control overrides. Missing inputs fail without online fallback.
Do not add network opt-outs, local/no-cache workarounds or repository load edges to
the policy. Validate actual sandbox denial with reachable controls and keep Bazel
remote transport, live Python refresh and networked test harnesses separate.

Preserve complete source inventories/tool/runtime inputs, independent SDK
snapshots, physical compiler provenance, worker/runtime agreement, canonical
serialization, relocatable models/indexes and operator isolation. Source bodies
excluded from configure enter canonical source indexing and the appropriate
compiler actions. Planning consumes the closed index.
Plan entries expose input membership without reading JSON in Starlark callbacks.
Each unit/archive is cached separately; stable recipes must preserve unrelated
object identities. Distinct image owners do not automatically share objects.
Do not broaden a compiler action back to the whole model/SDK merely to simplify
its input binding. Preserve conservative include completeness and measured limits. Do not replace stable hashing, explicit
selection or live Python resolution implicitly.

## Architecture And Tests

Read the [ADRs](docs/adr/README.md) before changing a contract. Retain the complete
rationale, alternatives, failure cases, phase/cache boundaries and validation
limits. Rewrite affected decisions, references, examples and tests as one coherent
current design; do not replace detailed decisions with summaries or append an
inconsistent migration story. See
[ADR 0014](docs/adr/0014-standalone-maintenance-and-validation.md).

All permanent tests and probes live under `tests/` with `bazel test` entry points.
Nested builds use isolated temporary workspaces/output bases. Never mutate an
application checkout or shared SDK extraction. Match verification to the changed
contract; aquery evidence, executed cache measurements and hardware acceptance
must remain distinct. Keep first-build setup visible.

Generated models, resolved locks, reports, release archives, credentials and
device-specific identifiers are not source. Agents may build, test and query;
`bazel run`, flashing and hardware access require explicit task authorization
under [AGENTS.md](AGENTS.md).

## Release Preparation

Build `//docs:esp_idf_api` and `//tests/distribution:esp_idf_release`. Validate
`//tests/distribution:esp_idf_archive_test`; the archive contains source tests,
fixtures, docs and generic examples so it can be checked independently. Packaged
documentation changes require distribution validation too.

The `.bcr` templates identify this repository but are not a published `0.0.0`
registry entry. Before registry submission, review the release version, license,
maintainers, archive URL and integrity. Standalone CI validates an
extracted release tree as well as the checkout. Neither preparing an archive nor
this repository automatically publishes a release or registry entry. Publication
and consumer deployment are separate authorized tasks.

## Documentation Structure And Visual Explanations

Preserve and expand all current contract detail when reorganizing documentation.
Use canonical thematic pages and entry points that explain the current subject,
group useful reading paths and describe each linked topic. Keep established
file/section URLs usable through headings or unobtrusive explicit anchors; avoid
restructuring narratives and repeated link-only heading trees. Add Mermaid when a reader would otherwise have to reconstruct a
nontrivial relationship and the visual clarifies a specific question. Introduce
the concepts first and put the diagram at that explanation, rather than in a
uniform page-level section. Navigation, simple sequences and topic labels do not
justify a diagram; link to a canonical model rather than repeating it. Preserve
the complete prose and review the visual's necessity, placement and meaning with
its text. Tests validate existing diagrams, not a diagram quota per page. Follow
[ADR 0021](docs/adr/0021-documentation-information-architecture.md) and the
[authoring guide](docs/documentation.md), including content, link, Mermaid and
standalone distribution validation. Keep documentation tools outside production
SDK/runtime/cache inputs.
