# Configurations and backend choices

[Documentation](../../README.md) · [Topic index](../esp-idf-build.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## SDK And Build Configuration

`esp_idf_project` describes a native BUILD-owned project. It requires
`project_name` and `project_version` and declares `deps`, available `imports`,
`cmake_inputs`, `kconfigs`, `project_kconfigs`, `kconfig_inputs` and optional
`project_scope`. Concrete imports may be selected through `deps`; available imports
alone select no root. Its BUILD package defines the logical project directory.

`esp_idf_import_project` describes an existing CMake project with an exact
`cmake_lists` File, complete `srcs` and optional `cmake_target` for projects with
several executables. It accepts the same dependency, resource and Kconfig inputs.
Its actual name and version come from CMake; BUILD supplies no metadata override.
Both rules provide `EspIdfProjectInfo` without running actions. Native name/version
strings are known during analysis; imported values are resolved during Configure
and stored in the existing model File carried by `EspIdfConfigInfo`. Generated
strings never determine labels, transitions, toolchains or output paths. Equal
Files deduplicate; conflicting Kconfig roles or logical resource paths fail.

Each SDK facade publishes `@<sdk>//:bootloader` through the same import rule. Its
original CMake entry and own `srcs` are Files under
`components/bootloader/subproject/`, selected from the existing source inventory.
SDK components and shared CMake infrastructure come from the selected SDK. The
facade adds no CMake execution or executable/Python resolution. Its project is
chip-independent and source-only; each SDK has its own binding. The complete SDK
remains a conservative Configure input, so narrower project `srcs` alone do not
promise finer invalidation for other SDK edits.

```starlark
esp_idf_project(
    name = "application_project",
    project_name = "example",
    project_version = "1",
    deps = [":application"],
    cmake_inputs = ["partitions.csv"],
)
esp_idf_config(
    name = "factory",
    project = ":application_project",
    sdk = "@image_sdk//:sdk",
    build_system = "v2",
    defaults = ["sdkconfig.common", "sdkconfig.application", "sdkconfig.factory"],
)
esp_idf_config(
    name = "ota",
    project = ":application_project",
    sdk = "@image_sdk//:sdk",
    build_system = "v2",
    defaults = ["sdkconfig.common", "sdkconfig.application", "sdkconfig.ota"],
)
esp_idf_config(
    name = "bootloader",
    project = "@image_sdk//:bootloader",
    sdk = "@image_sdk//:sdk",
    build_system = "v2",
    defaults = ["sdkconfig.common"],
)
```

`esp_idf_config` requires `project`, `sdk` and `build_system` (`v1` or `v2`).
`defaults` is an ordered list of regular Files; directory artifacts and config
targets are rejected. Project versions belong to projects. Imported metadata is
read from actual CMake/ESP-IDF properties; missing or invalid values fail. Declared
version files, project CMake and SDK fallback semantics determine imported versions.
Configure disables Git package discovery; ambient Git state is not an input.

Configs resolve independently from their own defaults and explicit Kconfig inputs.
Shared source defaults express common hardware, flash and boot policy once;
application-only settings can use an application overlay. Common defaults may
include custom-table selection and filename values: the SDK bootloader's non-OS
build skips CSV resolution and table generation. A filename value is not a File
binding. Only the application table producer requires its CSV in `cmake_inputs`.
Bootloader offsets, table offset and supported security constraints remain relevant
and must agree with the selected flash layout at checked placement.

Each imported project's SDKCONFIG, header, CMake and JSON files are prepared from
its own inputs before CMake. Projects suppressing native Kconfig generation consume
those files normally. Their actual final outputs are published with a model-digest
check, without resolving another Kconfig scope afterwards.

The incoming image transition supplies chip before project/config/component
analysis. One config has an instance per chip and remaining Bazel settings; images
referencing that instance share Configure and native layout actions. Direct config
requests require `--@rules_esp_idf//:chip=<chip>`. Factory, OTA and bootloader configs
have no config-to-config dependencies and can execute independently.

Shared defaults are source Files, so they fork into independent configurations.
Each branch selects its own project, ordered defaults and backend before producing
its native model. There is no shared mutable sdkconfig or config-to-config output
edge in this dependency graph.

```mermaid
flowchart TD
  D["Shared default Files"] --> A["App config: own project and ordered defaults"]
  D --> B["Bootloader config: SDK subproject and own ordered defaults"]
  A --> VA["App-selected v1/v2 backend"]
  B --> VB["Bootloader-selected v1/v2 backend"]
  VA --> MA["App native model/support"]
  VB --> MB["Bootloader native model/support"]
```

Native metadata tokens and app descriptors use actual values, native escaping and
31-character descriptor truncation. CMake may expose name/version through headers
or flags beyond app_desc. Image ELF/MAP/BIN basenames derive statically from image
targets. Packages name their published files from checked partition labels.

Analysis collects File handles and declarations. Configure performs preliminary
Kconfig, closed-catalog manifest solving and CMake, publishing an opaque model and
support tree. Native source bodies, resource-only edges and linker-fragment
contents remain outside the native Configure projection. Version variants can use
separate project targets sharing components; configuration inheritance is absent.
Changing a shared defaults File repeats every consuming Configure action even if
only an unused value changed. CSV bytes are not bootloader Configure inputs.
Downstream reuse depends on actual projected recipes and configuration children;
version changes can affect more than the app descriptor.

## CMake Project Imports

A direct import supplies the same project provider as a native declaration. Its
`cmake_lists`, complete `srcs`, optional `cmake_target`, deps/imports and explicit
Kconfig/CMake resources describe all inputs. Additional components belong directly
to that import. The SDK facade provides the default bootloader as `@<sdk>//:bootloader` through
the same rule, with no application CSV resource.
CMake may not acquire sources, repair submodules or install packages.

## Target Selection And Machine Semantics

The SDK must contain the chip toolchain and SoC directory. Its prefix/manifest target
support distinguishes the main compiler from ULP tools and handles multiple executable
prefixes in a distribution. RISC-V/Xtensa formats are supported without a chip whitelist;
unknown or ambiguous formats fail. CONFIG_IDF_TARGET must agree with the requested
chip. Additional SDK/chip declarations do not configure unused image variants.

The chip setting selects tools before execution; CMake produces actual ISA/ABI,
C dialect and libc settings in the opaque model. The backend applies those settings
to native/ordinary source compilation. It cannot generate later Bazel transitions.
Cross-host SDK compilers must match the complete inspected target contract. Actual
host distributions and all sysroot/tool Files remain action inputs.

Complete physical archive identity is full SHA-256 plus host/role/layout. Inspection,
semantic compatibility constraints and SDK facades reference those physical tools
without mirroring them. Matching machine contracts do not promise shared ordinary
objects or models across distinct image labels. See
[ADR 0009](../../adr/0009-sdk-derived-machine-toolchains.md).

## CMake Build-System Selection

v1/v2 is explicit per BUILD configuration. Both use File API codemodel-v2 and the
same backend; source membership/configuration/flags need not match between modes.
Switching SDK/build system therefore promises neither identical bytes nor hits.
Older Python/GCC/config/image capabilities are adapted from observed SDK/tool APIs,
not a guessed SDK minor cutoff. Unsupported entries/generators/probes fail, without
another adapter or relaxed constraints as fallback.

The complete declared catalog supplies compile semantics. Public/private/common and
additional strong target links select actual SDK work. Optional relationships do
not select extra archives/options, even if their headers/integration sources are
available to selected components. Applications using such integration must declare
its dependencies. Binary equivalence with every independently trimmed upstream
CMake project is not promised. The bootloader uses its native restricted catalog,
not an unfiltered application graph.

Validation uses representative architectures and changed adapter behavior.
Evidence records the exact release/chip/host/lifecycle executed; it does not
define a per-chip support whitelist. The
[adapter decision](../../adr/0015-cmake-build-system-adapters.md) and
[test matrix](../../testing/sdk.md#cmake-v1v2-compatibility-matrix) distinguish parsing,
analysis, actual builds, cache replay and hardware limits.

A signed image is directly usable as an OTA payload. For OTA verification without
hardware Secure Boot, select the SDK's `SECURE_SIGNED_APPS_NO_SECURE_BOOT` and
`SECURE_SIGNED_ON_UPDATE_NO_SECURE_BOOT` policy in declared defaults. Use
`esp_idf_partition(image = ":signed_app", ...)` for executable placement and
`esp_idf_partition(src = ":signed_data", layout = ":app", ...)` for signed data.
Publication revalidates public evidence, signing version and final padded size.
Packages require one executable signing key; independent data keys are allowed.

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)

### Specific related detail

- [Independent configuration decision](../../adr/0006-configuration-and-metadata.md)
- [Backend lifecycles](../../adr/0015-cmake-build-system-adapters.md)
- [Native configuration/backend execution](../../testing/sdk.md)
