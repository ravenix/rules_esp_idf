# Source inventories and manifest catalogs

[Documentation](../../README.md) · [Topic index](../esp-idf-build.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Independent Upstream Example Sources

Each [migration project](../../../examples/esp-idf/README.md) has an independent
MODULE, BUILD, README, Bazel version/settings and SDK declarations. From
its directory, `bazel build //:package` initializes its selected dependencies and
builds without a parent workspace, sibling or preparatory command. A development
local override selects the rules checkout; an explicit reviewed archive override
supports copied projects before registry publication.

Each example imports the public `<sdk_name>_sources` repository from its SDK
extension, under the apparent alias `esp_idf_example_sources`. That repository
is already provisioned for SDK 6.1: there is no second commit archive or extraction.
The selected SDK release/archive integrity identifies the original source bytes.
BUILD graphs stay local; no application CMake import or acquisition-time CMake is
used. Original sources, resources and defaults remain external to the rules release.

Each project explicitly selects source, Kconfig, defaults, resource and CSV labels.
Native declarations/resource-only graph edits are projected independently of
Configure. The original files also belong to the SDK's conservative full inventory:
editing a mutable SDK can rerun Configure, unlike editing a separately declared
application source body. Shared connection components are declared natively inside
each consumer; original local manifest paths become explicit dependency edges and
external manifest requirements retain their catalog semantics. SDK-relative
Kconfig includes resolve within the selected declared SDK without copied adapters.
An independent hash-pinned `http_archive` remains an option for unrelated projects.

## SDK Source Files And Native Inputs

SDK source repositories generate sorted explicit file exports and a complete
`sources` filegroup. Labels such as `@esp_idf_sources//:tools/tools.json` are
available after importing the selected SDK's sources repository.
There is no maintained SDK BUILD template or CMake-derived source grouping during
source materialization. Local wrappers validate source structure/version and keep
writes out of the SDK checkout; tools/cmake uses an isolated wrapper directory.

The configure model describes compile groups/public contexts, Kconfig sources/renames,
archive membership, linker/generator recipes and compiler specs. CMake include scopes
and implicit source-directory scopes may contain textual .c/.inc files or arbitrary
suffixes. Literal relative includes and actual generated producers remain significant;
macro-computed includes cannot invent undeclared roots. Absent include directories
are empty scopes. Unknown generated inputs fail explicitly.

Configuration and planning consume conservative complete SDK/import inventories
and selected tool/runtime trees. Configure shares one completed CMake File API/Ninja
snapshot. A sorted declared-file inventory supplies CMake scope membership; only
TreeArtifact children need runtime enumeration. Configuration-owned canonical lexical
records pass SDK/import textual dependencies to planning. Native bodies remain absent
from configure. Context-specific closures and immutable input sets share planning
work across units; each set is sorted, hashed and emitted once. Action templates bind
the resulting Files to individual compiler recipes. Internal indexes do not enter
compiler inputs and never substitute for the actual source/header Files.
Include scopes retain arbitrary suffixes and literal textual edges, including .c;
macro includes keep conservative applicable scopes. A depfile alone does not prune
those declared candidates. Native sources/headers retain ordinary generated File
producers. Source bodies and copts stay outside configure's graph projection when
not otherwise configuration inputs, but do participate in planning/compilation.

<a id="external-component-archives"></a>

## Manifest Source Catalogs

MODULE registers explicit manifest roots through `esp_idf_component_manager.from_manifest` in
`esp_idf/component_manager.bzl`. It provisions a configuration-independent candidate graph;
chip, build system, defaults, Kconfig and partitions remain exclusively in BUILD.
The extension runs the selected SDK's manifest/source adapters with its validated
Python snapshot. It never runs CMake or project Kconfig.

```starlark
components = use_extension("@rules_esp_idf//esp_idf:component_manager.bzl", "esp_idf_component_manager")
components.from_manifest(
    name = "managed_components",
    manifest = "//app:idf_component.yml",
    sdk = "@image_sdk//:sdk",
    provided_dependencies = {"vendor/driver": "//app/overlays/driver:idf_component.yml"},
)
use_repo(components, "managed_components")
```

| Attribute | Contract |
|---|---|
| name | Generated source catalog repository name. |
| manifest | Exactly one original YAML label per public repository; the technical root identity derives from this label. |
| provided_dependencies | Source-resolved identities, with optional namespace, mapped to original manifest anchors. |
| download_dependencies | True by default; permits acquisition of missing external candidates. |
| sdk | Direct SDK anchor selecting its matching local Component Manager runtime. |
| dependency_environment | Explicit non-secret source parameters; reserved runtime/chip settings are rejected. |
| refresh | Explicit discriminator for refreshing mutable registry/Git metadata. |

`@managed_components//:catalog` supplies `EspIdfComponentCatalogInfo`, not compiled
libraries. Registry candidates retain every possibly needed version in the observed
metadata snapshot, including solver-backtracking alternatives. Conditional ranges
are alternatives, never simultaneous constraints. Transitive candidate discovery is
bounded with an explicit failure rather than a silently truncated graph. Broad
ranges can download and stage substantially more sources than one image needs.
Acquisition can require access to sources in a branch later disabled by Kconfig.
No per-image minimal-download guarantee is possible before BUILD selection.

Overlays substitute acquisition sources before registry/Git access for their full
identity. Their versions still must satisfy active requirements. A broken or
incompatible overlay never falls back to a downloaded source. Root manifest overrides
are interpreted by the upstream solver before overlay substitution. Transitive
sources use the same policy. Unreachable overlays remain unmaterialized; a source
reachable only through a possible conditional edge can be materialized early.
`download_dependencies = False` performs no registry/Git acquisition. An unavailable
candidate matters only when its edge becomes active during offline solving.

Only declared roots and manifest dependency paths introduce sources. Local paths
must stay within explicitly anchored repositories; nested/sibling YAML is not an
implicit root. Source views expose complete inventories across foreign BUILD
boundaries without modifying the original files. Registry component-tree hashes
are checked separately from full archive-byte SHA-256 hashes. Git refs become fixed
commits with explicit subdirectory/submodule provenance. Equal physical archive
specifications are shared independently of SDK/image configuration.

The catalog records one metadata snapshot. Bzlmod reuse and the explicit `refresh`
discriminator control refresh; this is separate from live Python-index resolution.
A fresh catalog with open ranges can observe newer published candidates. Exact
manifest versions narrow that variability. Generated catalogs, locks and reports
are Bazel state, not checked-in prerequisites. Extension evaluation can visit several
registered catalogs together; lazy repository materialization does not prove lazy
registry requests for every sibling registration.
The catalog rejects overrides of `IDF_COMPONENT_MANAGER`,
`IDF_COMPONENT_CHECK_NEW_VERSION` and `IDF_SKIP_CHECK_SUBMODULES`. Its explicit
non-secret manifest environment enters offline
configuration. Conflicting values from combined catalogs fail before interpretation.

Each named component repository has this complete supported facade:

| Label in `@managed_components` | Contract |
| --- | --- |
| `//:components` | Contextual aggregate for its registered root manifest |
| `//:catalog` | Typed source catalog for explicit component declarations |
| `//components:<identity>` | One complete component identity, such as `espressif/mdns` or `local_component` |

`components` is one Bazel package. Namespace and component form the target name;
namespace names do not create nested Bazel packages. Slash-containing names are
intentional identity preservation, so examples always retain the explicit colon.

BUILD consumes `@managed_components//:components` or an identity-specific label
such as `@managed_components//components:espressif/mdns`. Each reference retains
the original root manifest context and repository catalog. Labels denote identities,
not chosen versions. The SDK solver selects versions offline during Configure.
The aggregate preserves active public/private root requirements and require: no;
an explicit unavailable identity fails rather than disappearing.
The catalog provider directly carries typed root manifest Files and source
provenance. There is no separate manifest BUILD declaration.
Native component declarations bind the root manifest to their BUILD-owned component
name. Acquisition uses a technical root name and never infers a native name from
the repository alias or directory. Conflicting native owners fail.
Each repository has one root, while a BUILD configuration merges all active root
catalogs and solves their constraints together offline. Equal candidates deduplicate;
conflicting metadata, environments or overlays fail. Physical archives remain shared
across root facades. Splitting roots must not create independently inconsistent
version solutions.

The active graph determines solver roots. The SDK solver evaluates conditions,
target support, overrides and public/private requirements against declared Files,
SDK builtins and imports. Missing candidates/version conflicts fail without network
fallback. `require: no` supplies available sources without native compile/link edges.
Generated manifests cannot authorize unknown acquisition after analysis.

Acquisition constructs the possible candidate catalog before the active solution
is known. Configure combines that catalog with BUILD's actual chip/Kconfig context
and declared SDK/import inputs. A missing active source ends at the error branch,
so the offline solver has no edge back to acquisition.

```mermaid
flowchart TD
  M["MODULE: explicit manifests and overlays"] --> A["Acquire possible registry/Git/local candidates"]
  A --> C["Immutable source candidate catalogs"]
  B["BUILD: active roots, chip and resolved Kconfig"] --> S["SDK solver during Configure"]
  C --> S
  I["Declared SDK builtins and imports"] --> S
  S --> G["Active version/condition graph and original Files"]
  S -->|"missing active candidate or conflict"| X["Fail offline"]
```

Manual immutable repositories and `esp_idf_import_component(cmake_lists=..., srcs=...,
component_name=..., identity=...)` declare an exact CMake anchor and complete
inventories without a parent search. A concrete import defaults its identity to its
declared component name; an explicit identity can bind it to a manifest dependency.
Full resolved identities remain separate from native CMake names and source/version
provenance. Registry shorthand uses the selected Component Manager's default
namespace; arbitrary explicit namespaces are preserved, while Git/local identities
may remain unqualified. Managed native names use the upstream build_name convention
(e.g. espressif/mdns -> espressif__mdns); concrete imports retain their explicit
component_name. SDK builtin fallback is a distinct binding to the actual SDK name.
Different identities cannot silently overwrite one native name. Single imports,
manifest scopes and aggregates use the same resolved identity-to-native mapping;
missing bindings fail. Public labels are //components:<resolved-identity>, including
//components:vendor/component and //components:local_component. The aggregate
:components retains active public/private requirements and require: no semantics.
BUILD-only imports cannot suppress earlier acquisition; use MODULE overlays when
that is required. Conflicting active manual/managed roots fail.

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)

### Specific related detail

- [Offline manifest resolution decision](../../adr/0015-cmake-build-system-adapters.md)
- [Candidate/physical source identities](../cache/repositories.md)
- [Independent example checks](../../testing/examples.md)
