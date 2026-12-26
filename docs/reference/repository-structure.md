# Repository Structure

`rules_esp_idf` is a standalone Bazel module. Paths below are relative to its
repository root, regardless of how a consumer obtains the module.

```text
MODULE.bazel                 Module dependencies, Python provisioning and standalone default
BUILD.bazel                  Internal build settings and distribution sources
.gitattributes               Canonical LF text checkouts, also included in source archives
tools/BUILD.bazel            Shared public command package/port settings
esp_idf/
  defs.bzl                   Public rule facade
  esp_idf_*.bzl              Public individual rule entry points
  esp_idf_embed.bzl          Single-file BINARY/TEXT declarations
  esp_idf_dependency_group.bzl Declaration-only groups with optional Kconfig predicates
  kconfig.bzl                Pure equals/all_of/any_of/not_ condition helpers
  esp_idf_project.bzl        Native project name/version and explicit inputs
  esp_idf_image.bzl          Chip-bound ELF/map/BIN build entry
  esp_idf_signing_key.bzl    Native SDK key metadata and derived public verification File
  esp_idf_config.bzl          Explicit SDK/project/defaults in the image chip context
  repositories.bzl           Public source views for consumer-owned component sources
  extensions.bzl             Public SDK selection and executable inventory
  component_manager.bzl      from_manifest acquisition; one catalog per root
  esp_idf_import_project.bzl  Explicit ESP-IDF CMake project imports
  providers.bzl              Public providers
  tools.bzl                  Advanced SDK-bound toolset selection/inspection
  python_tools.bzl           Public reviewed-tooling mirror configuration
  constraints/               Execution and machine constraints
  toolchains/                C++/Python toolchains and execution/operator platforms
  private/
    repositories/            SDK/tool/source/Python provisioning and compatibility
      source_files.bzl       Shared mechanical source inventories and explicit exports
      component_sources.bzl  Shared source views and original-root provenance
      component_catalog.bzl  Manifest acquisition and immutable source catalog bindings
      extension_metadata.bzl Bzlmod direct/dev imports and optional-facade boundaries
      extension_schemas.bzl SDK/catalog schemas shared with API extraction
      sdk.bzl                SDK/bootloader/component/command facade without host registration
      sdk_metadata.bzl       Phase-safe direct SDK anchor and private descriptor adapter
      constraints.bzl        Moving/explicit constraints outside physical SDK loads
      release_catalog.bzl    Pinned SDK releases and per-series constraints/Python versions
      sdk_declaration_schema.bzl  Pure schema validation and canonical SDK/host sets
      execution_registration.bzl  Declaration-only execution toolchain registration
      sdk_declarations.bzl   Declaration-only bridge without runtime reads
      execution_extension.bzl Internal SDK-owned tool inventories and registration
      sdk_python.bzl         Lazy catalog-based SDK Python selection and per-SDK host overrides
      python_process.bzl     Isolated repository processes and complete tool inputs
      managed_inputs.bzl     Isolated lazy tree-watch/fingerprint helper
      python_tools.txt       Reviewed native resolver-tool requirements
      python_inspector.txt   Reviewed repository-only ELF parser wheel
      python_runtime_impl.bzl Cacheable standard binaries over shared installed roots
      python_inputs.bzl      Selected interpreter roots and public package labels
      python_packages.bzl    Public rules_python bootstrap wheel adapter
      python_requirements.bzl Pure lock parsing, groups and version projections
      python_bindings.bzl    Independent binding/resolution/snapshot registrations
      python_binding.bzl     Explicit interpreter binding and provenance
      python_runtime_entry.bzl Local live-refresh entry over a cacheable runtime
      python_wheels.bzl      Hash-bound artifact plans and shared binary installations
      python_source.bzl      SDK-backend source wheels, outside binary load closure
      python_install.py      Repository-only public PyPA installer adapter
      python_resolution.bzl  Live constrained resolver with complete tracked inputs
      python_snapshot.bzl    Stable lock materialization, independent of resolver loads
    commands/                Modular SDK commands; no dispatcher or SDK registry
      flash.bzl              Fixed SDK/runtime binding and package provenance checks
      common.bzl             Complete runfiles, Windows companions and environment forwarding
      settings.bzl           Shared package/port settings and cache-boundary normalization
    rules/
      components.bzl         Native/CcInfo declarations and aspects
      catalogs.bzl           Typed candidate catalogs
      projects.bzl           Action-free native/imported projects
      config.bzl             Independent Configure and native layout artifacts
      image.bzl              Chip-bound image actions
      toolsets.bzl           Selected SDK execution toolsets
      sdk_sources.bzl        Dependency-light SDK source declarations
      declarations.bzl       Toolchain-free graph collection and group rule factory
      kconfig_conditions.bzl Bounded canonical postfix condition constructors/validation
      component_inputs.bzl   Shared native source classification and logical include projection
      embedded.bzl           Resource declarations, configuration projection and ASM actions
      compilation.bzl        Per-unit compile/archive templates and File binding
      linking.bzl            Link-plan expansion and regular ELF/map publication
      actions.bzl            Shared complete-input BUILD action registration
      imports.bzl            Shared concrete/SDK/catalog component declarations
      generators.bzl         Independent native producer action templates
      partition_tables.bzl   Config-owned native tables and layout compatibility proofs
      publication.bzl        Checked partitions and native-aware package actions
      security.bzl           Separate security planning/signing/verification actions
      flash_runtime.bzl      Local operator platform/Python normalization
      execution_policy.bzl   BUILD-only block-network requirements for image subprocesses
      compilation_tools.bzl  Private response-plan/launch capability forwarding
      providers.bzl          Shared declaration/artifact provider contracts
    common/
      serialization.py      Canonical JSON and byte digests
      paths.py              Lexical paths and logical-root expansion
      quoting.py            Separate CMake, Kconfig and GNU response encoders
    testing/                 SDK Unity host profile and bounded source projection;
                             independent of image and operator input closures
    importer/                CMake/Kconfig/File API/Ninja adapters and canonical models
      cmake.py               Shared snapshot with separate build/catalog projections
      producers.py           Output-addressed native CMake command and dependency graph
      harness.py             Scratch-owned catalog/imported-project template selection
      rendering.py           Strict Jinja2 document renderer and CMake quoting
      templates/             Whole-document .j2 views; cmake/v1 and cmake/v2 backend macros
      compiler_contract.py   Repository-only ELF/archive/target-payload contract objects
      lock_import.py         Ordered profile import session and canonical publication
      source_inputs.py       Indexed declared paths, lexical records and context-keyed closures
      inputs.py              CMake candidate scopes and generator/Kconfig input bindings
      managed_components.py  BUILD-only preliminary Kconfig adapter
      component_manifest.py  Shared manifest semantics and canonical source identities
      component_catalog.py   BUILD-only SDK-bound closed-catalog version solving
      component_discovery.py Repository-only raw candidate enumeration
      component_repository.py Repository-only discovery/Git/integrity process entry
    runtime/
      build.py               Configure/planning sessions and remaining image stages
      kconfig_conditions.py  Typed final and three-valued preliminary condition evaluation
      compilation.py         Stable recipes and factored, context-keyed File input sets
      source_index.py        Separate SDK/native canonical source membership and lexical projections
      compiler.py            Compiler/archive process dispatch
      compiler_entry.py      Snapshot-checked compiler-only entry
      linking.py             Stable link recipes and conservative native File selection
      entry.py               Lazy dispatch before loading graph/generator adapters
      checked_entry.py       Static snapshot validation before operation dispatch
      launch.py              Thin driver launch and compatible JSON recipe execution
      runtime.py             Per-process SDK versions and worker wheel validation
      tools.py               SDK generator protocol adapters
      producers.py           Isolated native producer execution with stable relative aliases
      publication.py         Canonical table/placement evidence and flash manifests
      security.py            SDK espsecure transforms and public signature evidence
      security_entry.py      Isolated security capability with SDK snapshot guard
      flash*.py              Operator-only driver and package validation
      provision_command*.py  Explicit confirmed V1 bootstrap operator entry
      provision_policy.py    Public package hashes and SDK eFuse read-only preflight
tests/
  host_testing/              Real-SDK Unity host compilation and execution checks
  unit/                      Parsers, canonical identities and runtime contracts
  analysis/                  Starlark provider/action and invalid-request tests
  repositories/              Fake SDK/tool archive and repository cache tests
  fixtures/image/            Standalone generic image consumer templates
  fixtures/ram/              Native/imported RAM, pure-RAM and flash consumer
  support/                   Fixture construction, shared network controls and graph/execution diagnostics
  integration/               Explicit real-SDK tests
  distribution/              Release packaging and archive consumer tests
examples/minimal/            Independent native project with its own MODULE
examples/esp-idf/            Migration catalog; no shared application MODULE
  <upstream example path>/   Independent MODULE/BUILD/README/Bazel settings
                            Original sources/resources use the selected SDK source repository
docs/
  adr/                       Rules architecture and cache decisions
  reference/                 Build/cache contracts and repository layout
  testing.md                 Test commands, fixture coverage and limits
.github/workflows/           Module-owned CI for the standalone repository
.bcr/                        Registry metadata and presubmit templates
AGENTS.md                    Module-scoped agent instructions
CONTRIBUTING.md              Contributor workflow
```

`docs/reference/esp-idf-support.md` owns the central ESP-IDF feature status,
qualification limits and links to executed evidence. Detailed public behavior
stays in build references; test topics own their measured results.

The [public API inventory](esp-idf-api.md) lists BUILD declarations, MODULE
extensions, providers, artifact selections and operator arguments. It owns the
interface list; topic references own detailed behavior and cache boundaries.

## Generated Repository Families

The [build reference](build/setup.md#module-and-build-ownership) defines
supported target facades. Apparent repository names are imported with `use_repo`;
Bzlmod canonical repository names are never a consumer contract.

| Repository family | Ownership and supported access |
| --- | --- |
| `<sdk>` | Public semantic SDK/components and SDK-local `//tools:flash`, `:encrypted-flash`, `:encrypt`, `:provision-v1`; see the [public API inventory](esp-idf-api.md#public-repository-labels-and-operator-commands). |
| `<sdk>//testing` | Optional testonly `:unity` and `:unity_main` host C/C++ capabilities; no additional extraction or executable runtime binding. |
| `<sdk>_sources` | Optional public original source Files and `:sources`; same extraction |
| `<catalog>` | Public `:components`, `:catalog` and `//components:<identity>` |
| `<selection>` from `esp_idf_tools` | Public `:request` selection artifact |
| `<sdk>_constraints` | Internal moving/explicit constraints acquisition; SDK exposes `:constraints` |
| `<sdk>_runtime_selection`, `_binding`, `_resolution`, `_snapshot` | Internal interpreter selection, provenance, live resolution and stable projections |
| `<sdk>_runtime_<group>_plan`, `<sdk>_runtime_<group>` | Internal hash-bound artifact plans and installations for binary/backend/source groups |
| `<sdk>_runtime_managed_inputs`, `_installed`, `<sdk>_runtime` | Internal tracked import inputs, installed runtime and live-refresh entry |
| `esp_worker_*` and its Python pipeline | Internal execution-host snapshot bound to a local SDK base |
| `esp_python_tools`, `esp_python_tool_*` | Internal bootstrap descriptor and uv/pip/setuptools/installer/packaging/ELF-parser packages |
| `rules_esp_idf_test_deps` | Development-only pip.parse hub for Python 3.10/3.12 test dependencies |
| `python_3_12_host`, `python_3_10_host` | Original rules_python interpreter repositories, reused by SDK/bootstrap composition and runtime tests |
| `esp_idf_sdks`, `esp_execution_tools`, `esp_idf_toolchains` | Internal declaration-only bridge, execution bindings and automatic registrations |
| `esp_dist_*` | Internal shared physical tool distributions, identified by full hash/host/layout |
| `esp_chip_*`, `esp_compiler_*`, `esp_target_*`, `esp_tools_*` | Internal chip constraints, compiler contracts, platforms and SDK/host toolset bindings |
| `esp_component_*`, `esp_component_git_*`, `esp_sources_*` | Internal shared archive/Git payloads and mechanical component source views |

Internal metadata and runtime repositories are implementation protocols. Their
exported files, test entry points and maintenance imports do not make them part of
the supported public facade. SDK command generation does not read installations
or add runtime edges to the source SDK. Physical extraction stays independent of
command/metadata-adapter implementation loads.

## Public Consumer Boundary

Consumers load documented entry points under `@rules_esp_idf//esp_idf`, including
mechanical component source views, and documented SDK capability labels. They own
SDK/component pins, build configurations, application BUILD files and
publication targets. Python initialization and package acquisition are internal to
rules_esp_idf; SDK and execution declarations suffice. `private/` is implementation detail; file export visibility
needed by repository machinery does not establish a supported consumer API.

Module tests use implementation details where required to verify internal
contracts. Examples and distribution consumers exercise the public interface. Each example
owns its complete MODULE and local Bazel settings; it does not depend on a parent
workspace or sibling project. Python runtime setup stays in the rules module.
Its explicit 3.12 standalone toolchain default does not set a consuming root's
Python default. SDK compatibility data/overrides and bootstrap bindings select versions explicitly;
runtime tests reuse the declared 3.10/3.12 interpreters without an extra test runtime.
Original example sources come from the selected SDK's existing hash-pinned source
repository, explicitly imported as <sdk_name>_sources. Its mechanical exports
contain no example-specific configuration or native targets. Each project owns its
selected source lists and shared upstream component declarations. A separately
pinned application archive is an explicit alternative for independently versioned
applications, not another SDK-example extraction. Only owned declarations/docs are
included in the rules distribution.
Release archives include public overlays, documentation, tests and fixtures so
that validation can run independently of the original checkout.

## Maintenance Boundaries

[Architecture decisions](../adr/README.md) define repository load boundaries,
physical extraction identities, source inventories, action inputs and image stage contracts.
The lightweight common package has no imports from importer/runtime and owns only
shared primitives. Its source/filegroup dependencies are part of distribution and
runtime declarations; operator-only code remains outside image inputs.
Repositories must not configure image. CMake results flow forward as model/tree
artifacts; providers carry declarations and File handles during analysis. Moving
implementation files must preserve those boundaries. The production importer library
excludes discovery, the repository CLI and compiler inspection; repository invocation
watches its CLI, discovery, shared manifest and process-environment files explicitly.
The inspector has its own Python library/package root. Harness templates are declared
importer data and distribution sources; their paths do not depend on a consumer's
checkout. Configuration/planning/catalog sessions own transient state and explicit
serializers own wire bytes. No internal object layout is a model schema. Network
policy lives only in BUILD Starlark, outside physical extraction implementations. Python adapters
remain where required by SDK/runtime interfaces; Starlark owns Bazel wiring.

All permanent tests and diagnostic probes belong under `tests/`. See
[testing](../testing.md) for the lightweight suites and explicit real-SDK checks.
GitHub workflows become active when this module is a repository root. Consumer
repositories own their application CI and deployment policy.

The operator-only `runtime/encryption_command.py` and its SDK command/runtime
binding consume checked packages outside productive artifact actions. The small
`encryption_policy.py` validates public manifests. `importer/tee.py` adapts explicit
TEE configuration and header snapshots; its CMake programs live in the declared
`templates/cmake/tee_*.cmake.j2` files. Independent filesystem, signing and TEE
examples live under the existing `examples/esp-idf/storage` and `security` trees.

Documentation has canonical thematic detail under `docs/reference/build/`,
`docs/reference/cache/` and `docs/testing/`. The build, cache and testing entry
pages explain their subjects and guide readers to the relevant detail. Stable
section URLs use headings or explicit anchors at those entries. ADRs retain
rationale and alternatives; `docs/documentation.md` specifies authoring and
visualization rules. `tests/documentation/` owns current API/URL/navigation/link/diagram checks
and their reviewed content fixture, with Bazel test entry points. Documentation
and validation tools do not enter productive SDK/runtime input closures.
