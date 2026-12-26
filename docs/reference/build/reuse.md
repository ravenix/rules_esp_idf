# Reuse, variants and distribution

[Documentation](../../README.md) · [Topic index](../esp-idf-build.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Cache Boundaries And Validation

| Change | Expected work and limits |
|---|---|
| Native source contents | Source indexing; equal directives/membership retain planners. Opted-in Linux C/C++ probes dependencies/configuration first; affected objects/archives follow actual output bytes. No configure from bodies alone. |
| Native source membership/copts | Add/remove units or change owning recipes without renaming unrelated objects |
| SDK/import source body | May rerun CMake/planning; unchanged projected recipes/inputs preserve unrelated objects |
| Inactive branch File | Source indexing; unchanged directives retain planning, no inactive compiler/archive actions |
| Native producer recipe/data | Its connected generator closure and downstream consumers; unrelated recipes stay separate |
| Model/configuration tree | Planning/indexing inputs; compilation/link consume actual required configuration Files, image conversion consumes its argument recipe |
| Selected runtime/tools | Complete selected role inputs remain; compiler/archive omit configure adapters and CMake/Ninja, retain full SDK Python packages and compiler/extra tools |
| Owned link option/fragment | Affects linking; does not itself belong to unrelated compile recipes |
| Application partition CSV | Owning Configure/layout, checks/packages and changed projected stages; not the independent facade bootloader Configure |
| Separately declared embedded resource | Its assembly producer, consuming compiler units and downstream artifacts; conservative include scopes can also retain payload Files. SDK-backed resources remain SDK configure inputs. |
| Native linker fragment | Linking and downstream artifacts; fragment contents are not Configure inputs. |
| Effective sdkconfig.h | Complete consuming compiler inputs; a changed header can invalidate every consuming translation unit, including changes to unused definitions. |
| Project version or second image | Project metadata affects its consuming configs and actual settings/headers; different image owners have separate output trees |
| Partition selector/package output_dir | Validation/publication changes preserve upstream image actions when their inputs remain equal |
| Unselected-host inventory | No re-extraction of equal selected archives or renaming equal target compatibility |
| Operator-only implementation | No image action input or physical extraction invalidation |

There is one `EspIdfCompile` action per active translation unit and one
`EspIdfArchive` action per component archive. Bazel controls their parallelism;
there is no internal compiler threadpool or persistent private subcache. CMake,
source generation, planning, linking, conversion, checking and packaging have
separate action boundaries. Compiler/archive templates expand after planning,
without loading generated BUILD files or creating target labels. The tested
Bazel >=9.0.2 baseline provides the experimental map_directory API; compatibility
and execution behavior are checked with synthetic and real consumers.

Plan trees contain compile/archive recipe JSON plus directory-entry bindings for
sources, shared header sets and ordered archive membership, plus per-unit/archive
GNU response files. Starlark callbacks inspect File entries, not JSON contents.
Starlark binds selected GCC/G++/ar Files from the complete declared toolset. The
small process entry validates the selected SDK runtime on every worker invocation
and launches the driver; it does not import CMake, graph or source parsers. Version
and wheel checks share requirement parsing and distribution lookups within that
process, without caching validation across workers. Complete custom toolsets can
retain the JSON-only protocol, including plans without response Files and opaque
driver trees. Only module-owned runtimes with the private response capability
select the fast path; existing public runtime labels and the legacy JSON protocol remain available.

Compile progress names the actual source File owner. Generated tree children name
the producing label and relative path; expansion creates no source target labels.
Recipe paths and logical root tokens are internal relocation identities, separate
from these labels. `/IDF` and `/IDF_BUILD` compiler prefix maps preserve deterministic
debug paths and resulting image behavior.

Compilers use original sources with complete bounded source/header/configuration
inputs. There is no separate compiler-probing stage or image opt-in: fewer compiler
starts did not establish a wall-time advantage over its preprocessing/filesystem
costs. Effective `sdkconfig.h` changes can therefore rebuild every consuming unit.
SDK/native indexing, stable planning and link/image projections apply automatically.
[ADR 0016](../../adr/0016-canonical-build-projections.md) describes the boundaries and
remaining limits. Opaque compiler specs/responses/plugins retain complete native
link inputs; no SDK-version or content-hash allowlist enables pruning.

`EspIdfSdkSourceIndex` caches complete SDK/import metadata independently of
configuration and native bodies. The closed `EspIdfSourceIndex` combines it with
native/configuration/generated metadata for CompilePlan; it never rereads SDK
bodies through that projection. Body-only edits rerun source indexing, preserving CompilePlan and
GeneratorPlan when the index bytes remain equal. Input-set markers
are factored so a distinct File is emitted once while each compiler retains the
same union. Original bytes remain inputs to the actions that consume them.
`EspIdfLinkPlan` projects native inputs and a thin recipe, falling back to all
native Files for opaque options/scripts. SDK/import/configuration inputs remain
complete. ELF/map tree children are published as the existing regular Files.
Image conversion reads only its own arguments and ELF.

Bazel controls compiler concurrency through `--jobs` and available local/remote
resources, using its normal action resource estimates. Rules do not reserve custom
compile/archive/plan CPU or memory amounts and do not impose hard process limits.
The backend runs one compiler per expanded action. The archive template expands
after the object tree completes. The separate templates preserve their existing
mnemonics under the pinned API, which has no per-child mnemonic override. Late
CMake/Kconfig selection and shared inventory indexing keep planning in one action;
there is no analysis-time source discovery or extra planning worker pool. Scheduling,
complete-tool input checking, sandbox creation and Python startup remain real costs; reducing metadata
work does not eliminate those per-unit costs. First-build throughput, unchanged
builds, source edits and cache replay are measured separately.

`EspIdfCompilationInfo` exposes opaque artifact handles for tooling. Images
also provide `esp_idf_compile_plan`, `esp_idf_objects` and `esp_idf_archives` output
groups, allowing inspection/build of those stages without requesting ELF linkage:

```sh
bazel build //:application --output_groups=esp_idf_compile_plan
bazel build //:application --output_groups=esp_idf_objects
bazel build //:application --output_groups=esp_idf_archives
```

Bazel 9.3.1 aquery omits these templates and their expanded children.
Use execution logs/profiles for actual compiler arguments, File inputs and cache
hits. Distinct image owners do not automatically share object paths or links.
See the [cache reference](../esp-idf-cache-audit.md) for complete costs and evidence.

## Cache Validation

Run the small/repository suites in [Testing](../../testing.md), then relevant explicit
real-SDK tests. Graph probes describe inputs and reachability; aquery action keys omit
input contents and are not measured hits. Use execution logs/profiles and SHA-256
outputs for baseline, unchanged, source edit, source return and clean disk replay.
A native source change must compile only that source for each of the two affected
fixture configurations, without CMake; return/replay must restore byte-identical
image and positive hits for individual object/archive actions.
Report launcher preparation separately. A local disk result proves no remote transport.

## Multi-Chip And Multi-SDK Analysis

Prepare isolated consumers with SDK-supplied chips:

```sh
PYTHONPATH=. python3 -m tests.support.multi_chip_check --work-dir /tmp/idf-chips --output-base /tmp/idf-chips-output --version 6.1-beta1 --chips esp32s3 esp32c6 esp32p4
PYTHONPATH=. python3 -m tests.support.multi_sdk_check --work-dir /tmp/idf-sdks --output-base /tmp/idf-sdks-output --check-isolation --check-mismatches
```

These inspect source/runtime identity, ordinary declarations, application and imported project images,
conversion/check/package and flash analysis. They do not compile foreign binaries or
measure execution-cache hits. Chip/libc round trips need equal raw definitions/inputs
and retained cache outputs before reuse is claimed. Actual host/worker builds and
hardware acceptance remain independent.

## Distributable Rules Layout

Public entry points live under esp_idf; implementation under esp_idf/private. Source
releases, Stardoc, registry preparation, tests/fixtures/examples and CI belong to this
module, independent of an embedding checkout. Python initialization belongs to
the rules module. See [layout](../repository-structure.md),
[consumer setup](../../migration.md) and [contributing](../../../CONTRIBUTING.md).
Generated locks, reports, runtime installations and archives stay untracked.

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)

### Specific related detail

- [Canonical projections](../../adr/0016-canonical-build-projections.md)
- [Evidence comparison method](../cache/verification.md)
- [Executable template/replay checks](../../testing/templates.md)
