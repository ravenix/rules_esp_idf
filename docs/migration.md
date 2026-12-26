# Standalone Projects And Native Migration

This guide defines a standalone consumer through public rules. The
[build reference](reference/esp-idf-build.md) specifies attributes and cache limits;
[minimal example](../examples/minimal) and [upstream examples](../examples/esp-idf)
contain complete independent projects.

<a id="acquire-original-application-sources"></a>

## Declare Sources And SDK

Select the development module from its private Git repository:

```starlark
bazel_dep(name = "rules_esp_idf", version = "0.0.0")
git_override(
    module_name = "rules_esp_idf",
    branch = "main",
    remote = "ssh://git@github.com/ravenix/rules_esp_idf.git",
)
```

The runner needs Git/SSH access to the repository. Keep authentication outside
the source tree. The module stays at `0.0.0` during development on `main`; use
`commit` instead of `branch` when a consumer needs a fixed source revision.
Examples in the rules checkout select their surrounding module through relative
`local_path_override`; a copied consumer should use its own source selection.
rules_python 2.5.0 is available
through Bazel Central Registry and requires no separate archive override. Explicit
SDK declarations own source/version, constraints, Python snapshots and execution
capabilities. The rules module registers execution toolchains automatically.

```starlark
idf = use_extension("@rules_esp_idf//esp_idf:extensions.bzl", "esp_idf")
idf.sdk(name = "image_sdk", version = "6.1")
use_repo(idf, "image_sdk")
```

Use the direct `@image_sdk//:sdk` anchor in MODULE and BUILD. An SDK can expose its
already materialized original sources through `<name>_sources`; native examples
reuse that repository without another SDK extraction. SDK/host prerequisites and
access to unavailable declared dependencies remain explicit.

## Acquire Manifest Candidates

```starlark
manager = use_extension("@rules_esp_idf//esp_idf:component_manager.bzl", "esp_idf_component_manager")
manager.from_manifest(name = "dependencies", manifest = "//app:idf_component.yml",
                      sdk = "@image_sdk//:sdk")
use_repo(manager, "dependencies")
```

One manifest root creates one catalog. MODULE acquisition is independent of chip,
Kconfig and CMake; BUILD resolves active requirements offline. Native components
bind manifest names in BUILD. Use `provided_dependencies` for explicit acquisition
overlays, retaining full registry/Git/local identity and declared manifest anchors.
Version conflicts and unavailable active sources fail without acquisition fallback.

## Declare Components And Projects

Components own complete native source/header/options/dependency and Kconfig
inputs. Dependency groups can express execution-time Kconfig conditions without
owning compilation; ordinary and embedded resources enter explicit deps.

Use `esp_idf_project(project_name=..., project_version=..., deps=...)` for a native BUILD project.
Import an existing CMake project directly with `esp_idf_import_project`, exact
`cmake_lists`, complete `srcs` and optional `cmake_target`. Add its required
resources, Kconfig definitions and extra components there. Native CMake determines
imported names and versions. Consume the default SDK bootloader directly as
`project = "@<sdk_name>//:bootloader"`; the facade uses the same import rule and
binds only the bootloader subproject's own Files.

## Configure And Build Images

Configs select their own project, SDK, build system and ordered defaults. A native
project declares explicit `project_version`; an import uses its actual native
version. Configs have no version override. Shared source
defaults express shared hardware/boot policy; app-only Files stay on app configs.
Bootloader configuration has no dependency on app configuration. The adapter
prepares its own native SDKCONFIG before running imported CMake.

Images supply chip through an incoming transition and independently build
ELF/MAP/BIN with target-derived filenames. Config/project labels can be reused for
several chips. Generated values never create analysis labels or selects. Direct
config requests require an explicit chip setting.

## Bind Layouts And Publish

Native Kconfig/CMake selects CSV and table producers. Declare custom resources as
project cmake_inputs. Each config owns demand-driven table actions forwarded by
images; the `esp_idf_partition_table` image output group requests the native BIN
without image compilation.

`esp_idf_partition(image=..., partition=...)` checks placement against its image's
layout. For a bootloader or a distinct layout context, specify
`layout = ":app_image"`. Raw `src` requires that image reference. Compatibility
checks validate exact native output or non-OS flash/layout/security constraints;
custom-table defaults alone require no CSV input on the bootloader.
Partitions generate only a validation JSON as their default output and forward
original image File handles. Packages consume that proof and the original files.
Several checked placements can reuse one image. An absent table producer is never
replaced by a copied or inferred table.

Packages explicitly list checked `partitions`, include the primary table once and
collect actual native auxiliary artifacts. They revalidate proofs, sizes, types,
source/binary contracts, filenames and physical overlaps. An absent OTA producer
creates no placeholder. Operator flash commands select prepared packages; artifact
builds never access hardware.

## Reuse And Validation

Declare inputs/components, projects, configs, images, checked placements
and packages in dependency order. Reuse project and config labels across chips;
reuse one image label across publications. Distinct image owners and chip configurations retain distinct outputs.
Metadata or CSV changes can rerun Configure/planning and affect compiler inputs.
Stable projected recipes preserve only actually unchanged unit actions.

Repository, action and download caches have separate identities. Extension/owner
renaming can cause one-time invalidation; unchanged archive hashes can still reuse
download bytes. Live Python resolution can require index access after server
restart. Every productive action carries `block-network`, enforced only by a
supporting sandbox/worker policy. Bazel infrastructure networking remains separate.

Run the named unit and analysis suites in [testing](testing.md). Real-SDK builds,
cold initialization, cache replay and hardware acceptance have separate validation
scope and must not be inferred from passing static/analysis checks.
