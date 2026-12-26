# Small contract suites

[Documentation](../README.md) · [Topic index](../testing.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Small Contract Suites

```sh
bazel test //tests:esp_idf_unit_tests //tests/analysis:esp_idf_analysis_tests
bazel test //tests:esp_idf_repository_tests //tests/distribution:esp_idf_archive_test
bazel build //docs:esp_idf_api //tests/distribution:esp_idf_release
```

Small-suite qualification uses Linux x86_64 and the explicitly selected Bazel
version. API generation, source packaging, archive independence and documentation
contracts have separate checks. Documentation validation covers current public
API entries, supported URLs, topic reachability, local links and Mermaid syntax;
complete content retention and diagram meaning require semantic review. These
are small-contract, distribution and syntax results. The [native SDK](sdk.md), [data producer](data.md),
[RAM](ram.md), [security](security.md) and [independent example](examples.md)
pages own their separately executed artifact and cache claims.

Unit tests cover CMake v1/v2 protocols, shared snapshot validation, indexed
inventories, distinct quoted/directive lexical projections, textual include suffixes
and relative edges, source/flag/link recipes, generators and producer errors, canonical
serialization, Kconfig/manifest conditions, compiler payloads, runtime guards,
image/size policies, archive member names and relocatable archive indexes. Frozen
v1 payload digests cover ELF32/64, both byte orders, REL/RELA/group references,
NOBITS/vendor section types and GNU/BSD/duplicate archive members. Ten harness
variants check complete file membership and rendered contents with explicit workspace/
adapter-root substitution; these substitutions do not establish raw action equality.
Strict Jinja2 rendering preserves foreign CMake/assembly variables, ordered byte
directives and final newlines, and rejects missing values and undeclared entry paths.
Both backends expose the same macro names; document names share one version-directory
convention. Structure tests enforce module-level namespaces and ordinary Python
method names without method/state collisions. Test rendering uses a development-only
pip.parse hub containing reviewed, hash-pinned Jinja2/MarkupSafe and packaging
wheels for Python 3.10 and 3.12; its checks need no live SDK snapshot. Binding units
check complete FilesToRunProvider inputs, rejection of undeclared interpreters,
static checked-entry argument forwarding and preservation of worker/SDK provenance.
The source wiring and unit checks do not establish native launcher, sandbox or
cache replay behavior of the rules_python 2.5.0 tool closure; those need the separate
repository/analysis and SDK suites.
Launcher tests keep graph, generator, template and ELF parser imports off the per-unit
path. Source distribution tests carry templates into standalone archive consumers.
The source-input regression exercises 200 units with a shared cyclic/macro header
scope and asserts bounded graph work, one read per new body and shared set hashing.
It checks ordered search-context isolation, declared-inventory/walk equivalence,
configuration index reuse and exclusion of adapter metadata from compile inputs.
These are deterministic scaling/completeness assertions, not wall-clock speed claims.

Declared-File unit tests cover external Plugins-style `includes = ["include"]`,
nested headers/filegroups, repository identities, source/generated projection
order, ambiguous directories, package/dot/parent fallback, invalid paths and
case-sensitive translation-unit classification. Binding tests check internal
headers never become units/public headers, unchanged native Configure projection,
complete indirect/macro public-header inputs and unique internal requests for primary outputs
for repeated operations and trees. Pure Starlark unit coverage executes the
projection helper without an SDK. These checks do not establish real compiler
lookup, sandbox input completeness, generated-producer scheduling or cache hits;
those require the separate analysis and executed integration/repository suites.

Kconfig-condition tests consume actual programs emitted by the public Starlark
helpers and exercise nested equals/all_of/any_of/not_, typed scalar equality, empty
identities, preliminary unknown truth tables, strict final unknown diagnostics,
inactive parents, independent active paths and malformed/bounded programs. Analysis
rejects malformed postfix programs before execution and checks SDK standard CSV
membership without extra project-resource bindings.

Execution-backend tests cover nested dependency groups, contextual builtin aggregate
selection, group-private consumption, public/local native interfaces, original manifest
scopes, ordinary-library
quote/system includes and local defines, selected SDK closure, C++ standards,
owned link options, archive grouping and optional-branch exclusion.

Starlark analysis tests exercise the production public rules against SDK-free
fixtures. They cover provider graph collection, manifest/import declarations,
configurable dependencies, module command selection, normalized direct/selected
package and local runtime paths, missing selections, shared/distinct chip instances,
independent config/default inputs, direct imported project descriptors, shared
config-owned layout handles, missing-chip diagnostics and static ELF/MAP/BIN
providers. Configure excludes native source bodies, and image compiler/link
inputs exclude placement layouts. Cross-config compatibility outputs contain a
proof without a synthetic table. Unit tests check actual imported metadata and
requested-version mismatches, independent imported SDKCONFIG preparation,
publication of actual native Kconfig outputs, producer equality, non-OS settings/
security/custom-CSV mismatches and package revalidation of all proof bindings.
These small suites do not execute firmware or SDK integration builds.

CI runs the small suites on Bazel 9.0.2 and 9.3.1, including the selected pinned
binary in nested tests. The compatibility regression builds the rules_python
interpreter with a fresh repository-contents cache, removes its original output
base and replays that cache in a second output base. This checks the interpreter
relocation needed by isolated consumers.

Publication tests cover explicit membership, multiple application/data entries,
automatic native OTA inclusion/deduplication, empty native indexes, conflicting
explicit/native placements, automatic primary table inclusion, binary/model/table evidence, incompatible settings, size
limits, overlap, duplicate placement and partition names matching manifest fields.

RAM artifact units cover the explicit resolved-mode opt-in, rejection of a
matching flash size policy, preserved SDK conversion arguments and stamp helpers,
and missing/ambiguous or unsupported producers. Publication units reject RAM
image/layout compatibility and placement with both complete and absent flash
settings, and reject a RAM model substituted after a flash placement proof was
created. These checks are available through
`//tests/unit:esp_idf_build_system_test` and
`//tests/unit:esp_idf_publication_test`. They do not establish native RAM linking,
BIN loading, runtime memory sufficiency or compatibility across SDK/chip/backend
combinations; those require a separate Real-SDK scenario and hardware validation.

Repository tests use tiny fake SDK/tool archives for actual provisioning rules,
selection, complete tree watches, directory additions and restart/cache behavior.
They check release/adapter/host validation, explicit local host policy, source
exports and checkout immutability. Foreign-worker consumers declare `platforms`
directly for their OS/CPU constraint labels. Foreign-host analysis uses deliberately
nonfunctional binaries: selection there is not execution evidence. Shell archive
fixtures declare Linux x86_64 compatibility; portable parser/runtime unit tests
have no such restriction. SDK-free suites can download Bazel dependencies but do
not download a complete ESP-IDF SDK.

The tool-cache probe requests the compiler payload repository alongside both SDK
bindings. A poisoned inspector must fail and recovery must succeed without changing
physical archive stamps. Querying only cached downstream toolset files does not
establish execution of the separate inspection repository.

The release regression can reuse verified dependency downloads with
`--test_env=RULES_ESP_IDF_TEST_REPOSITORY_CACHE=/path/to/cache`; guarded queries
still disable new downloads. A separate live constraints case checks the actual
pinned upstream bytes. A changed mutable URL must fail integrity validation,
rather than silently replacing a reviewed pin.

The archive consumer uses `archive_override` from another workspace and public
BUILD rules. It builds synthetic foreign component exports, checks foreign package
boundaries and verifies original BUILD files are unchanged without accessing the
source checkout. Release artifacts include standalone sources, docs, tests and
fixtures; they exclude generated locks, reports, credentials, pycache and outputs.

## Documentation contracts

`//tests/documentation:esp_idf_documentation_test` is part of the small suite.
It checks the public BUILD declaration/provider inventory against the current
exports, relative links and section anchors, supported entry URLs, topic
reachability and the structure of existing Mermaid blocks. Topic discovery uses
the current build/cache/testing source pages, including newly added topics,
rather than a fixed inventory from a documentation reorganization. Stable entry
URLs may use a heading or an explicit HTML anchor beside the relevant current
topic link. Anchor markup inside fenced or inline code is an example, not a
destination. There is no diagram quota; need and placement require editorial
review. Complete content, examples, qualifiers and canonical ownership are reviewed
against the parent change. No historical text snapshot is required at test time.

```sh
bazel test //tests/documentation:esp_idf_documentation_test
```

The optional local `//tests/documentation:esp_idf_mermaid_test` runs the actual
Mermaid parser with explicit Node, Mermaid and DOM module paths. It also requires
a malformed diagram to fail. The [authoring guide](../documentation.md#validation-commands)
records invocation and tool-isolation requirements. Parser success establishes
syntax, while semantic review establishes correct phase/owner/cache/permission
meaning. Neither establishes native execution or hardware behavior. The supported URL fixture is a current public contract, with no source revision,
content hashes or relocation aliases. Intentional URL changes require an explicit
contract review. Negative tests remove a public API entry, disconnect a topic,
delete a supported anchor, break a link and truncate a code fence; each must be
detected by the same checks used on the repository.

## Executed Documentation Checks

Executed on 2026-12-26 on Linux x86_64: all 80 unit/analysis/host targets
passed with Bazel 9.0.2 and 9.3.1. The API/URL/navigation/link checks
validate current documentation contracts. With Bazel 9.3.1, the selected
Mermaid parser, generated API, source archive and independent extracted
small-suite/API checks passed; standalone host archive qualification
executed SDK 6.1 and 6.1.1 cases. These are host/static/distribution
results, separate from the native feature evidence linked below.

Documentation qualification runs the current-contract target, API generation and
the release archive checks from the checkout and an independent extraction.
The explicit parser uses Node 22.14.0, Mermaid 11.12.2 and jsdom 26.1.0 in a
separate validation directory. It must accept the repository's existing diagrams
and reject the malformed negative control. Parser packages do not enter MODULE,
SDK provisioning or productive runtime/action inputs.

Content review retains complete requirements, examples, commands, alternatives,
error behavior and measured limits with their canonical topics. Diagram review
checks necessity, placement and acquisition/data flow, independent configuration,
actual actions, cache invalidation, selection/error paths and operator/evidence
boundaries. Diagram counts are observations rather than coverage targets. These
checks establish no native SDK, remote-worker, device or hardware acceptance;
those retain their separately recorded methods and matrices.

## Related contracts

- [Architecture decisions](../adr/README.md)
- [Build reference](../reference/esp-idf-build.md)
- [Cache boundaries](../reference/esp-idf-cache-audit.md)
- [Validation and limitations](../testing.md)
