# ADR 0006: Projects, Independent Configuration And Native Metadata

## Status

Accepted. Project declarations bind inputs; independent BUILD actions resolve
SDK-specific CMake/Kconfig semantics and actual project metadata.

## Decision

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

## Conditions And Compilation Identity

Use `esp_idf_dependency_group(kconfig_conditions=[...], deps=...)` for unconditional
or conditional dependency grouping. Every listed condition must match; the empty
list matches. `esp_idf_kconfig.equals(symbol, value)` compares resolved unprefixed
Kconfig keys with exact bool/int/string types. True is not integer 1, and strings
are never interpreted by truthiness. all_of, any_of and not_ compose conditions;
empty all_of is true and empty any_of is false.

Helpers produce canonical schema-1 postfix programs. The real rule accepts an
attr.string_list, validates identifiers, typed operands, operators, stack shape
and a 4096-instruction group limit during analysis, and carries decoded programs
through the Configure projection. Flat programs avoid recursive Starlark evaluation.
Malformed expressions fail before execution; these values are neither executable
code nor Kconfig-derived Bazel settings. Declaration-only SDK groups use the same
factory without loading C/C++ aspects, execution bindings or Python provisioning.

Preliminary manifest/Kconfig convergence uses true, false and unknown. NOT unknown
stays unknown; false AND unknown is false, true OR unknown is true, and remaining
unknown combinations stay unknown. Only true groups select dependencies in that
pass. Candidate Kconfig roots remain available independently of branch activation.
An unknown source cannot bootstrap its own unavailable Kconfig definition through
its condition. Existing bounded passes and cycle/nonconvergence errors remain.

Final evaluation validates every referenced symbol in each reached group before
boolean reduction. Unknown symbols fail even when another operand determines the
result; diagnostics do not depend on operand order. A group under a false parent
is not reached and introduces no unknown-symbol error. False branches supply no
compiled nodes or interfaces; another active path may still select a member.
All candidate deps must nevertheless be valid Bazel targets and their Files can
remain planning inputs. There is no inactive-branch no-fetch or no-producer promise.
Ordinary Bazel select remains analysis-time configuration, including selection of
condition lists; it cannot inspect generated sdkconfig. Descriptor topology/condition
changes can reconfigure image; native source bodies and compile options alone are
not configure inputs. Public/local
native edges both participate in Kconfig/manifest selection. Manifest input membership uses typed declarations and exact File bindings, not
the basename `idf_component.yml`; a resource with that name is still a resource.
Pure embedded nodes/edges, separately declared resource
bytes and native linker-fragment contents stay outside Configure; worker-bound
resource producers and the active link plan own those inputs. SDK-backed example
Files are also in the conservative SDK inventory and retain that configure boundary.
Original SDK-relative Kconfig includes use the explicitly selected SDK and its
complete declared Files; external Kconfig includes require explicit bindings.


Canonical models retain logical project roots, resolved values, selected sources,
ordered dependency semantics and actual metadata references. Configure/source
indexing consume conservative inventories. SDK/import indexing is independent of
configuration/native bodies; native indexing merges its closed records. Planning
reads the resulting canonical index. Compilers retain their original complete
bounded header/configuration inputs, so effective sdkconfig.h changes can still
invalidate every consuming unit.
Individual compiler actions consume their own recipes and complete selected
runtime/tools. Equal config values across different image owners do not guarantee
shared object actions. CSV changes can alter native CMake decisions and legitimately
recompile affected units. Version changes can reach public headers or flags.


## Layout And Validation

Each configured config owns separate native table and publication actions. Their
handles are forwarded through images; neither is an image compilation input or
part of image DefaultInfo. Checked placements select their own image's layout by
default and may explicitly select another image's layout. The bootloader config
is independent of the application; checking its placement requires the selected
app layout. See [publication ownership](0013-label-based-image-entry.md).

Unit and SDK-free analysis tests establish input/provider boundaries, metadata
validation and deterministic projections. Real-SDK builds, worker compatibility,
cache replay and hardware acceptance require separate execution evidence.
