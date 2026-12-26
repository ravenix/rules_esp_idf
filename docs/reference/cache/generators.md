# Generator and publication reuse

[Documentation](../../README.md) · [Topic index](../esp-idf-cache-audit.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Native Generator Projections

CMake's empty dependency-free phony source sentinels outside the build tree do
not produce files and do not enter the native producer index. This includes CMake
module-template regeneration bookkeeping. Real command/dependency paths still
require explicit declared roots and File bindings; source sentinels cannot hide
actual CSV/script inputs or authorize undeclared tool/project inputs. Complete
selected CMake/tool distributions remain Configure and generator tool inputs.

Generator planning consumes the model/configuration and selection-only declarations and projects active producer
closures into separate canonical recipes, input markers and output markers. Each
connected native closure has one expanded action. Editing another closure changes
neither its recipe bytes nor source bindings. Complete selected tools/runtime remain
inputs. Support copying has its own group; compiler actions consume individual
configuration/generated children rather than a blanket tree or full model.
Native producer paths use stable relative aliases, including path-bearing assembly
comments. Explicit CMake path tokens derive from their logical path, so adding
another mapped input does not renumber existing bindings. No hidden Ninja execution or persistent producer cache exists.

Custom CSV/CA Files belong to project cmake_inputs and can rerun Configure.
Standard SDK inputs retain their conservative complete inventory boundary. A CSV
change can alter native CMake layout decisions; only unchanged projected unit
recipes and input bytes permit unit reuse. Different configured owners retain
separate output paths. Upgrading adapters or action protocols can invalidate broad
action sets once without changing physical archive extraction specifications.

Native publication uses the same independent producer templates. Configure captures a single output-indexed native graph. Compile, layout and
publication demands project independent closures; native flash registrations supply
auxiliary artifacts and placement contracts. A package demands publication
trees from all contributing configurations, checks their layouts and deduplicates
identical native outputs. The OTA producer binds its native size argument, script
and complete worker runtime/tools, with only configuration support it reads. A
change to unrelated configuration support does not alter that projected recipe.
An empty index represents an absent native target; package assembly emits no fake BIN.

Each connected producer closure has its own recipe and bound Files after demand
selection. An edit confined to A's inputs has no edge to B's action; shared tools
still affect both. These conceptual action-input branches do not promise shared
actions across distinct configurations or demand projections.

```mermaid
flowchart TD
  M["One configured output-indexed producer graph"] --> D["Select compile, layout or publication demand"]
  D --> A["Connected closure A: canonical recipe"]
  D --> B["Independent closure B: canonical recipe"]
  FA["A's source/configuration Files"] --> GA["Expanded action A"]
  A --> GA
  FB["B's source/configuration Files"] --> GB["Expanded action B"]
  B --> GB
  T["Complete selected tools/runtime"] --> GA
  T --> GB
  GA --> OA["A's generated outputs"]
  GB --> OB["B's generated outputs"]
```

The SDK-owned `//tools:flash` executable selects its SDK directly. Shared
`@rules_esp_idf//tools:package` and `//tools:port` settings supply invocation inputs.
The command binds exactly one local runtime; source `:sdk` has no executable edge.
Package and runtime boundaries clear both settings after actual package selection;
Python action tools apply the same normalization. A port change alters invocation
configuration/environment without changing firmware/package/runtime artifact paths.
Another command adds only its own dependencies. Equal physical SDK/tool/component
archive specifications retain their existing extraction identities. SDK descriptors
contain static provenance and lazy labels, with no live locks/constraints bytes;
metadata-adapter and command implementations are outside physical extraction loads.
Owner/label/descriptor changes may cause one-time analysis/action invalidation.
These invariants do not imply zero rebuilds on upgrade or establish executed cache
hits; replay and graph checks remain separate validation.

Changing only bootstrap Python can repeat repository tool execution and compiler
inspection, but does not change immutable archive specifications or add the
bootstrap interpreter to target-payload identity. SDK Python version/binding changes may
change SDK snapshots, wheel ABI and dependent actions; they do not re-extract SDK
sources. Adding an SDK or editing an unselected catalog series may
reevaluate declarations and selection repositories while unchanged selected
descriptors, locks and projections preserve downstream content reuse. The selection
JSON contains only the selected interpreter label and version. Its repository name
and downstream runtime/binding names are stable; implementation/specification
changes can still cause one-time invalidation and need no cache deletion. The
catalog load remains outside physical extraction implementations. Catalog edits
may reevaluate Python selection, but only the selected label/version enters the
stable descriptor; unselected release or constraints/Python entries do not enter
its serialized bytes.
The declaration-only bridge canonicalizes SDK and host-set order without reading
SDK/runtime repositories. Reordering equivalent declarations preserves its bytes.
Changed declarations repeat shared execution selection; equal physical specs keep
their materialization boundary. The source facade and execution registration have
separate implementations; registration contains labels, not installed runtime reads.
Python interpreters retain their static MODULE declarations and rules_python
namespace, with no new registration authority or distribution wrappers.
Additional SDK runtime bindings can still broaden execution-toolchain analysis;
this is distinct from flash's single-SDK graph. Shared tools or snapshot changes
retain their legitimate invalidation. An implementation upgrade can invalidate
repository/action work once and is not a steady-state cache regression.

Unit and SDK-free analysis tests exercise native metadata/producer graphs,
source-aware identities, package checks and normalized artifact paths. Nested
SDK-free tests execute compiler/archive templates and local disk-cache replay,
including edits to inactive sources and equivalent Kconfig conditions. These
fixture measurements do not establish remote execution or the complete SDK/chip
matrix. [Testing](../../testing.md) records real SDK validation separately;
recipe/path equality alone is not a measured cache hit.

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)
