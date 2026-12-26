# Components, groups and C/C++

[Documentation](../../README.md) · [Topic index](../esp-idf-build.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Components And Images

The build reference specifies complete contracts for
[components and groups](#native-declarations-and-manifests),
[embedded resources](resources.md), [images/layouts/providers](images.md),
[signing and TEE](security.md), and [package/operator invocation](flash.md).
The component and ordinary C/C++ detail remains on this page.

Load aggregate `@rules_esp_idf//esp_idf:defs.bzl` or the matching individual rule
files. Public provider types are exported through `esp_idf/providers.bzl`.

| Rule | Responsibility |
|---|---|
| esp_idf_component | Native source/header/options/dependency declaration |
| esp_idf_dependency_group | Declaration-only deps with optional execution-time Kconfig conditions; no compilation or archive |
| esp_idf_import_component | Explicit CMakeLists interpretation and complete source catalog |
| esp_idf_import_project | Exact ESP-IDF CMake project entry and complete source inventory |
| esp_idf_project | Action-free project name, topology, imports and explicit inputs |
| esp_idf_config | Independent Configure and demand-driven native layout/publication actions; explicit project/SDK/defaults |
| esp_idf_embed | Declare one BINARY/TEXT resource, resolved by an image |
| esp_idf_image | Select chip, compile selected closure, link ELF/map and convert BIN through separate actions |
| esp_idf_partition | Assign an image/data payload to a named partition and enforce its bounds/table contract |
| esp_idf_package | Assemble checked partitions, their primary table, native publication artifacts and flash manifest |

### Native Declarations And Manifests

`esp_idf_component` accepts `srcs`, `hdrs`, `deps`, `local_deps`, `includes`,
`local_includes`, `defines`, `local_defines`, `copts`, `cxx_standard`,
`component_name`, `kconfigs`, `project_kconfigs`, `kconfig_inputs`,
`linker_fragments` and `alwayslink`. Header-only and empty nodes remain valid.
Components do not compile when built alone.

`srcs` declares translation units and local textual/additional Files. Only the
case-sensitive extensions `.c`, `.cc`, `.cpp`, `.cxx`, `.s` and `.S` compile
independently; unknown extensions are additional inputs, never implicit C.
`hdrs` declares public Files/filegroups regardless of extension and never compiles
them independently or implicitly exports their parent directories. Internal
headers belong in `srcs`. Neither include attribute collects additional Files.

`includes` exports ordered logical directories; `local_includes` resolves the
same way but affects only the owner's compilation. For a normalized entry such
as `include`, analysis examines directory ancestors of the owner's declared
`srcs`/`hdrs` Files. A full directory-segment suffix match identifies a logical
repository-relative directory: `include` matches
`components/plugins/include/nested/api.h` at `components/plugins/include`.
Only those declared Files participate, not dependency inventories, CMake or
filesystem searches. Multiple Files/filegroup members under the same directory
are one match. More than one independent matching directory/repository fails
with all candidates; use longer relative paths to disambiguate directories.
If different repositories have identical logical directory paths, split them into
separate component declarations and consume their explicit public interfaces.

The rule projects the selected directory using actual Bazel File metadata, so
repository aliases and generated outputs require no user-written execpaths.
Original and generated Files with the same repository-relative directory share
one logical identity. Their physical search directories appear source-first,
then generated; ties use lexical physical-path order. Attribute order is
preserved with stable deduplication. Header contents never determine paths.

With no declared match, entries retain package-relative meaning. Dot and paths
containing a `..` segment always retain package-relative meaning and are
lexically normalized; they do not infer a common component root. Absolute paths,
backslashes, colons, NUL, Make-variable expressions and execution-root escapes
are rejected. TreeArtifact contents are unknown during analysis and cannot
establish matching nested directories; an unmatched path uses the same
package-relative fallback. Generated regular headers should expose their desired
logical directory in their output paths.

```starlark
esp_idf_component(
    name = "plugins",
    srcs = ["@sdk_sources//:components/plugins/plugins.c"],
    hdrs = ["@sdk_sources//:components/plugins/include/plugins_api.h"],
    includes = ["include"],
)
```

Public header interfaces and conservative compiler-input bindings are separate.
A public header's provider retains its declared implementation/textual candidates
for indirect and macro includes, without turning those candidates into public
headers or exporting local search paths. This is not rules_cc-style header access
enforcement; complete conservative inputs remain required.

Public `deps` export consumed public interfaces. `local_deps` participate in the
owner's compilation and transitive link closure without re-exporting consumed
headers/defines/SDK interfaces. A dependency's own local settings stay local to
that dependency. `local_includes` and `local_defines` do
not propagate. All dependency kinds retain cycle, SDK, Kconfig and manifest checks;
a local edge is not an acquisition bypass. Public reachability through another
path still exports that interface. Original SDK/manifest private scopes retain
upstream semantics. A manifest on `local_deps` contributes all of its requirements
to the owner without exporting them, including its original public requirements.

### Dependency Groups

`esp_idf_dependency_group(name, deps = [...], kconfig_conditions = [])` groups
supported declaration dependencies, including other groups, SDK descriptors, CMake
imports, manifests, resources and supported CcInfo libraries. It has no source,
local_deps, SDK, chip or toolchain attributes and registers no firmware actions or
archive. Empty conditions are unconditional; otherwise every condition must match
resolved Kconfig. The matching branch supplies dependencies and exported interfaces;
a false branch supplies neither. All candidate labels and Files remain declarations
available to analysis and planning.
The consuming component chooses whether the group belongs in deps or local_deps.
Each member retains its own local boundaries and compile/archive identity.
Configuration and image root lists accept groups; late configuration obligations
remain rejected at the image boundary. Normal visibility, testonly and select rules
apply to the real graph edges.

Every SDK facade exports `:components` as an esp_idf_dependency_group and individual
`//components:<name>` descriptors. Individual selection requires that component to
be available in the resolved SDK/chip/Kconfig/project catalog. The aggregate selects
all available builtin SDK candidates in that context, including configuration-only
interfaces, without selecting unrelated external import/managed candidates. A
restricted bootloader catalog remains restricted. Foreign SDK identities fail.
SDK requirements remain transitive; explicit users choose roots, not every member
of the dependency closure. Aggregate selection can increase compilation, header
contexts, archive/link work and cache storage; it never implies alwayslink.

```starlark
esp_idf_dependency_group(name = "drivers", deps = ["@image_sdk//components:esp_driver_gpio"])
esp_idf_component(name = "app", srcs = ["app.c"], local_deps = [":drivers"])
```

### Ordinary C/C++ Libraries

A source aspect collects supported cc_library sources, headers and public CcInfo
contexts through ordinary deps. The backend recompiles those declarations for the
configured machine; host analysis archives are not used as image inputs. Retain
quote/system includes, public/local defines, own copts/linkopts and alwayslink.
Generated Files retain their ordinary producer actions. Optimization follows Bazel
mode; native components retain SDK application settings and explicit C++ standards.

Non-source CcInfo provides already-target-compatible static inputs. Prefer static
then PIC-static archives, deduplicate diamonds and merge alwayslink to its strongest
request. Ordinary and local archives are grouped before SDK archives for reverse
references, with whole-archive state properly scoped. Include ordinary archives in
ldgen. Dynamic/interface-only libraries, linkstamps and LTO inputs are unsupported
by this static-input path. The source bridge is a declared subset, not every native
C++ feature/transition. Prebuilt ABI provenance remains consumer-owned.

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)

### Specific related detail

- [Optional SDK Unity and independent host testing](host-tests.md)

- [Native/CcInfo decision](../../adr/0004-ordinary-cc-dependencies.md)
- [Compiler and configuration inputs](../cache/actions.md)
- [Template/compiler tests](../../testing/templates.md)
