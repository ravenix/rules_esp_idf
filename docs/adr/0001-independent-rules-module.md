# ADR 0001: Independent Rules Module

## Status

Accepted. Application architecture and deployment policy belong to consumers.

The module is maintained at `github.com/ravenix/rules_esp_idf` on `main`, with
development version `0.0.0`. Consumers select its Git source explicitly and keep
private-repository authentication outside declarations. Module tests, examples,
documentation and CI belong to this repository and require no application checkout.

## Context

An ESP-IDF integration must support unrelated applications, independently named
SDKs, chips, Python snapshots and standalone consumers. Shared rules cannot depend
on an application repository name, protocol namespace, component inventory or
deployment policy. Source provisioning, analysis and execution have separate ownership even when
demand-driven repository evaluation overlaps other work within one command.
Repository evaluation owns all dependency/tool acquisition. Productive image
subprocesses require no external network and carry `block-network`, including
expanded compiler/archive actions and child processes. This preserves remote cache
and execution transport outside tool sandboxes. Explicit networked repository/SDK
test harnesses have a separate test-execution contract. Configuration produced by an action cannot create analyzed targets,
select branches or toolchain transitions for that same build.

The integration puts image-specific CMake interpretation in BUILD actions. It
therefore uses an execution-time component graph and declared action templates.
Bazel >=9.0.2 expands those templates into individual compiler/archive actions
using the files of a generated plan tree. The target graph and toolchain selection
remain analysis-time declarations; execution expansion creates no new labels,
select branches or transitions. The API is experimental and its behavior is pinned
and covered by executed cache regressions.

## Public Boundary

Publish one Bzlmod module named `rules_esp_idf`. Public application rules live under
`esp_idf/`; `defs.bzl` is the aggregate facade and individual rule files expose the
same implementations. SDK repositories expose semantic `:sdk`, `:constraints`,
`:components`, `//components:<name>` and `//tools:flash` targets. The executable
selects its SDK; shared `@rules_esp_idf//tools:package` and `//tools:port` settings
supply invocation inputs. Consumers declare no flash rule or Python runtime.
Original files belong exclusively to the optional `<sdk>_sources` repository.
MODULE and BUILD select the same `@<sdk>//:sdk` anchor; private repository-phase
metadata adaptation does not evaluate BUILD providers.
Public providers are re-exported through `providers.bzl`.
`esp_idf/repositories.bzl` exposes mechanical source views for consumer-owned
acquisition repositories. Export visibility required by repository machinery does
not make `esp_idf/private/` a supported consumer API.

Resolve labels with Bazel repository mappings, never by guessing canonical module
or repository names. Generated SDK facades use resolved labels; implementation
labels remain relative to this module. Python import roots do not depend on an
embedding checkout layout. Changing the module's acquisition from a local override
to a release archive must not change the consumer's public BUILD loads.

## Ownership And Provisioning

The module owns its direct rules_cc, rules_python and platforms dependencies,
explicit source/constraints selection, reviewed resolver bootstrap, tool provisioning,
generated Python snapshots, source/runtime descriptors, execution/operator
bindings and SDK facades. Its reviewed bootstrap uses its own rules_python
interpreter without overriding a consumer's default Python policy. SDK-owned
compatibility policy, live resolution and hash-bound package installation prepare
both import and action runtimes internally. Consumers select SDKs and their available execution
host inventories; SDK checkers validate the internal interpreter selection. Ambiguous
and conflicting registrations fail. Each root owns dependency source overrides.
The standalone module and independent consumers select the reviewed upstream
rules_python release or a compatible registry entry; a dependency MODULE cannot
supply a root override. Source selection is separate from SDK snapshot resolution
and the consuming root's ordinary Python default.

Every example is an independent consumer with its own MODULE, Bazel settings,
SDK-owned capability declarations and native BUILD declarations. Original ESP-IDF examples use
the explicitly selected SDK source repository, exported as `<sdk_name>_sources`
through the SDK extension. An explicit `use_repo` alias supplies the original
example files without another archive or extraction. No parent/sibling workspace
supplies project configuration.
Shared upstream example components are declared inside each consumer. The rules
distribution contains owned declarations/docs, never those upstream sources.

Consumers own SDK/component pins, named SDK registrations, BUILD image
configurations, ordered defaults, application Kconfig, declared CMake inputs, application
sources/dependencies and publication names. MODULE provisions manifest candidate catalogs, sources and runtime
capabilities. BUILD owns chip, CMake v1/v2 selection, native components, explicit resources/linker fragments and explicit
CMake imports. Zero external components is a valid configuration.

`esp_idf_import_component` supplies CMakeLists.txt and complete source inventories;
`esp_idf_import_project` supplies an explicit ESP-IDF project entry.
`esp_idf_component` supplies native declarations. Each registered root manifest owns one public repository with :components, //components:<namespace>/<name>
and :catalog. Shared esp_idf_import_component declarations carry SDK/catalog identities
or concrete CMake inventories. Native components depend on individual identities or
the context-resolved aggregate;
configuration merges all active catalogs before solving. Acquisition walks
possible requirements without selecting chip/Kconfig or combining alternative
constraints. BUILD configuration activates roots and runs the SDK's solver offline.
Overlays replace sources while retaining active version constraints. Image actions
never download registry sources, initialize Git submodules or install packages.
Missing candidates and incomplete inputs fail without online fallback. Both CMake
lifecycles disable SDK-managed acquisition, update checks and submodule repair.
Imported projects must consume fully provisioned sources, including dependencies
otherwise acquired with FetchContent or custom downloaders. Additional possible candidates
can be fetched for inactive branches; minimal downloads are not promised.
There are no protocol adapters, component-name allowlists or consumer-specific
defines in shared rules. Generated bindings remain ordinary library dependencies.

A standalone consumer selects its SDK and execution-host inventory with idf.sdk.
The module registers its ESP-IDF execution toolchains internally. rules_python
registers its requested interpreters through its own hub; this module adds no
version-specific Python registrations. SDKs own their runtime implementations and
local command capabilities. Consumers retain execution-platform ownership and
root toolchain registration priority. No private compiler
downloads, private pip hubs or bootstrap internals are consumer obligations. Names
are unique within registration namespaces; the module's own SDK runtime is
development-only and provides no replaceable consumer default.
SDKs do not maintain a process-global active version or chip.

## Explicit Inputs And Selection

Declare source roots, manifests, releases, component inventories and configuration
inputs. Do not scan a consumer project or ambient environment to add roots, locate
an SDK/interpreter or fill missing semantic selections. An unrelated nested or
sibling manifest is not a new requirement root. Explicit Bazel globs are declarations;
complete inventories of declared trees are invalidation inputs, not discovery policy.

Authoritative metadata may interpret those declarations: the SDK defines its
catalog, chip toolchains, Kconfig, generators and recommended tool versions;
registered manifests define active versions and public/private requirements.
The backend follows these edges within declared inputs. Unknown/missing sources,
ambiguous selections and unsupported producer protocols fail explicitly.

SDK tags require an exact catalog version or paired source/constraints labels.
The module's own SDK is development-only. SDK execution_hosts defaults to ["local"]
and declares available tool variants; an empty inventory permits source-only use.
Bazel chooses the execution platform, independently of the firmware target. Local
Python resolution follows the declared bootstrap host policy. SDK compatibility
data chooses a Python version from actual SDK metadata. An SDK can override its
series version or supply a complete version/host-interpreter pair. Static MODULE
declarations provide the standard host repositories; their Labels are derived
from version strings outside the release catalog. Unknown local series require
an explicit selection. BUILD tools use the matching
registered Python version on the selected worker. There is no executable-only
runtime override. Bootstrap interpreter configuration remains independent.
`RULES_ESP_IDF_HOST` is not an input. ARM32 floating-point ABI needs an explicit host.
Images declare chip and configs declare explicit SDK/build-system/version in
BUILD. The incoming image transition supplies chip to config/project/component
analysis; native CMake supplies machine flags during execution. Projects are reusable
declarations with a stable logical directory, name, deps/imports and explicit
Kconfig/CMake inputs. Configs reference projects and ordered defaults.

The project directory belongs to the project declaration's BUILD package, even
when its config lives elsewhere. Imported CMake anchors bind their complete source
inventories. `project_scope` distinguishes semantics without a filesystem search.
Each config independently consumes its own declared defaults and Kconfig definitions. SDK, project, version, resources and flash tables
remain separately bound. No parent config or conventional filename authorizes
undeclared discovery. See [configuration](0006-configuration-and-metadata.md).

## Automatic Build Initialization

One `bazel build <target>` initializes and builds the requested target from its
checked-out sources and public declarations, including with empty output,
repository and action caches. SDK/tool/Python provisioning, source views, generated
libraries, CMake configuration and artifact stages are dependencies of that command.
No separate setup, fetch/sync, query, lock-generation or environment activation is
a prerequisite. Generated state belongs to Bazel, not the consumer checkout.

Supported Bazel/host/system prerequisites and access to declared repositories remain
explicit. Missing access, an incompatible snapshot or unavailable SDK selection
fails within the build with a useful diagnostic. Inspection and refresh commands
are optional maintenance tools. Caches affect performance, not correctness. Live Python refresh can still need
its index after server restart with populated caches. No fully offline command is
implied. Technical external-network isolation requires a supporting sandbox or
validated worker policy; standalone execution cannot supply it and sandbox-local
localhost remains available. There is no per-image network opt-out.
Selected bindings are lazy; graph-wide extension inspection can intentionally
visit more bindings than a single image build.

## Phase, Provider And Action Boundaries

The SDK label exports source/tool/runtime data through providers. Image rules
register actions against their own rule context; the SDK does not export callable
actions or mutate another target's action graph. Providers carry declarations and
File handles forward. A canonical model and configuration TreeArtifact remain
opaque during analysis. Their execution-time contents cannot generate new labels.
This follows Bazel's [rule/provider model](https://bazel.build/extending/rules).

Analysis declares configure/generate/index/plan actions and compiler/archive/link templates.
Configuration shares one completed File API/Ninja snapshot and projects declared
inventories through CMake scopes. A configuration-owned lexical index passes
conservative textual dependencies to planning without placing native bodies in
configure inputs. An independent SDK-index action caches full SDK/import records.
A source-index action merges them with native/generated lexical records;
planning consumes the closed canonical index, reuses context-specific closures and
emits shared immutable input sets. These are action-local computations and declared
artifacts, never a persistent workspace or private dependency cache.
After their input trees exist, actions.map_directory invokes a top-level callback
that sees File entries and registers individual execution actions. It cannot read
arbitrary recipe contents or create targets. Plan directory entries identify units,
input sets, sources and archive members; JSON recipes carry arguments for tools.
Each translation unit and component archive has its own scheduling/cache boundary.
Objects remain children of output trees, without separately addressable BUILD labels.
Native C++ tooling integration and query visibility differ from native CppCompile;
execution logs establish the actual expanded work. Link, conversion, checking and
package actions remain separate, with complete tools and provenance.
[Action caching](https://bazel.build/remote/caching) requires complete inputs and
reproducible outputs; provider use alone proves neither.

## Names And Implementation

Owned module-level functions use `esp_idf_*` / `_esp_idf_*`, classes/providers
`EspIdf*`, module constants `ESP_IDF_*` / `_ESP_IDF_*` and action mnemonics
`EspIdf*`. Python methods, attributes and parameters use ordinary `snake_case`;
internal methods use one leading underscore. A class already supplies its namespace:
`EspIdfTemplates.render()` and `EspIdfCompilePlan.resolve_inputs()` do not repeat
`esp_idf_`. Name methods by their operation and distinguish them from stored data
(`build_profile()` versus `profile`). Preserve foreign SDK/schema identifiers,
protocol methods, serialized operations and public Starlark/CMake names. Apply module-level naming to generated declarations too.
Starlark owns declared source inventories, File/label binding, tool role selection,
action expansion, inputs, outputs and scheduling edges. Python owns upstream
CMake/Kconfig interpretation, late graph/recipe serialization, conservative lexical
input discovery, binary inspection and required worker/runtime adaptation. Late
CMake data cannot move into analysis or create labels, transitions or select branches.

Configuration/import/planning/link sessions own scratch state and ordered processing.
Link sessions distinguish archive ordering, generator dependencies and driver execution.
A completed `EspIdfCmakeSnapshot` is shared by separate build and catalog projections.
The closed component catalog owns candidate identities, explicit local bindings,
manifest memoization and provenance; SDK-specific solver subclasses are created only
when solving and capture that catalog, without changing foreign model fields.
Preliminary Kconfig/manifest and final CMake/manifest convergence remain distinct,
bounded algorithms with their own cycle and missing-symbol errors. Session objects
are internal state, never automatically serialized or hashed.

CMake and assembly programs are declared Jinja2 templates. Python supplies plain,
validated data, ordered component/version lists and explicitly selected backend
capabilities. Templates own source syntax, presentation loops and optional blocks;
CMake retains control flow that executes during configuration. No pre-rendered CMake
fragments or callbacks enter the template context. Whole-document templates cover
catalog, imported-project hooks/metadata, components, manifest requirements, link
capture and toolchain;
symmetric `cmake/v1/backend.cmake.j2` and `cmake/v2/backend.cmake.j2` macro modules
encapsulate lifecycle differences. Shared blocks are extracted only when they have
one coherent reused responsibility. Names use `snake_case` plus the output language
extension and `.j2`; version is a directory dimension. Generated output paths and
CMake include/defer boundaries remain stable.

The renderer uses `StrictUndefined`, explicit CMake quoting, UTF-8, LF and retained
final newlines. HTML autoescaping is disabled for CMake/assembly. Its environment
and loaded templates live only for one operation, with no persistent bytecode or
rendered-output cache. Templates read no SDK/filesystem state and perform no discovery.
All template imports/includes are packaged module sources. Jinja2 and MarkupSafe
belong to the selected constrained generator runtime, with the same hash-locked,
SDK-owned platform-aware package provisioning. They do not become
resolver bootstrap or repository-only inspector dependencies.

Binary inspection delegates ELF header and section parsing to reviewed repository-only
pyelftools layouts. A separate contract object applies the module's debug/symbol
normalization, exact numeric v1 hash framing and archive policy. Only measured
symbol/relocation scalar loops bypass full record decoding, using library-defined
geometry. Planning passes a node-specific compile context rather than sharing the
last node's mutable fields; catalog provenance uses explicit keys, never object IDs.

A thin process dispatcher keeps graph/generator/template/parser imports out of
per-unit launches. Complete required tool/runtime declarations remain intact even
when an operation imports only a subset. Repository-only inspection packages and
component acquisition code are not image runtime dependencies. SDK code, worker
runtimes, operator runtimes and application code have distinct ownership. Source
packages do not require independent versions without independent consumers/releases.

## Alternatives And Consequences

Application-local dependency implementations, handwritten SDK source tables,
checked-in generated models, BUILD parsing and nested Bazel violate the public
boundary or duplicate authoritative metadata. Repository-time CMake could supply
a fine-grained graph before analysis, but would put build configuration outside
BUILD. Action templates permit per-unit execution while retaining BUILD-owned
CMake and explicit source acquisition. They require a newer Bazel baseline and
an explicit directory-entry protocol; compatibility must be tested rather than
assuming ordinary analysis can decode action outputs. Exact cache consequences are in
[ADR 0008](0008-repository-cache-boundaries.md).

## Validation And Limits

Start an isolated consumer with a build in empty output/repository/action caches,
require real generated artifacts, then test unchanged and restart builds. Synthetic
initialization establishes wiring, separately from real CMake/linking. Validate
public loads, repository mappings, SDK-owned Python policy, independent consumer
Python defaults, default/custom execution bindings,
duplicate errors and consumption from a release archive without the source checkout.

Repository reuse, semantic model equality, configured graph size, artifact
reachability, raw action identities, executed cache hits and hardware behavior
are separate claims. Labels/paths can change cache identity even with equivalent
semantics. See [ADR 0014](0014-standalone-maintenance-and-validation.md).

## Shared Starlark Utilities

Production include-path normalization uses bazel-skylib's `paths` module after the
existing declaration/security checks. The module therefore declares Skylib as a
normal dependency; analysis tests also use its public test helpers. SDK beta/rc
version parsing retains its SDK-specific grammar rather than Bazel-version
semantics. Conflict-checking dictionary merges, typed machine-setting providers
and CMake/shell protocol parsing retain their own contracts. Generic utility
replacement is justified by equivalent behavior and smaller code, not dependency
availability alone.
