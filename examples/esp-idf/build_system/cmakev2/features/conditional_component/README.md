# Conditional components: represent the candidate graph before Kconfig runs

Unlike the simpler examples, the original project uses explicit CMake v2 project,
executable, binary and publication calls. The main component creates a static
library and conditionally includes and links logging and math utilities. The
migration replaces those application-level CMake operations with native rules.

## Rebuild the component graph

1. Read the project's `CMakeLists.txt` and `main/CMakeLists.txt`. The project calls
   `idf_project_init`, builds an executable from `main`/`esptool_py`, then declares
   binary conversion, size checks and flash metadata. The main library's
   conditional include/link calls are the source of the two optional graph edges.
2. Declare `logging_implementation` and `math_implementation` with their exact
   original C sources in `srcs` and public headers in `hdrs`. Each declares
   `includes = ["include"]`, matching the original PUBLIC include directory;
   the rule resolves the external path internally from declared Files. Logging's
   SDK requirement stays in `local_deps`; each utility exports only its public
   header/search interface. There are no private include directories here.
3. Wrap them in `logging_selected` and `math_selected`, gated by original
   `EXAMPLE_ENABLE_LOGGING` and `EXAMPLE_ENABLE_MATH` through
   esp_idf_dependency_group.kconfig_conditions and esp_idf_kconfig.equals. The application depends
   locally on those wrappers and retains its original Kconfig definitions.
   All candidates exist during analysis; resolved Kconfig selects their active
   compile/link participation later. No generated BUILD file creates new targets.
4. Use `esp_idf_config` and `esp_idf_image` for the executable and
   binary stages. `esp_idf_partition`, `esp_idf_package` and the optional operator
   target take over placement, validation and flash metadata responsibilities.

## Exercise enabled and disabled variants

`configuration` references original defaults. `disabled_configuration` adds the
small local `sdkconfig.disabled` after them; it only turns off the two example
features. Those are intentional variant settings, not a copy of upstream defaults.

```sh
bazel build //:package //:disabled_image

# Optional development operation: writes the complete package to this device.
bazel run @example_sdk//tools:flash \
  --@rules_esp_idf//tools:package=//:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0
```

The normal ELF contains `log_info` and `math_add`; the disabled ELF must contain
neither implementation. The dependency catalog may still acquire candidates, and
planning can observe candidate files. Disabled implementations must not produce
compiler/archive actions or exported interfaces. The integration case checks
symbol exclusion separately from a successful build.

The disabled variant removes compile/link participation after analysis has
already collected the candidates. These selection edges distinguish that late
choice from acquisition and planning, which may still observe candidate Files.
They create no new Bazel targets.

```mermaid
flowchart TD
  D["Analysis: declared logging/math candidates and their Files"] --> K["Execution: resolve original Kconfig predicates"]
  K -->|"predicate true"| A["Active dependency and public interface"]
  A --> U["Member compile/archive actions and image link"]
  K -->|"predicate false"| N["No interface or compile/archive participation from this edge"]
  D -.->|"acquisition/planning may still observe candidates"| P["Candidate preparation remains possible"]
```

## Source and project setup

[Original project CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/build_system/cmakev2/features/conditional_component/CMakeLists.txt) and [main component CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/build_system/cmakev2/features/conditional_component/main/CMakeLists.txt)
are migration references for the SDK 6.1 files selected here. The [BUILD](BUILD.bazel)
contains the complete native declarations. This directory owns its [MODULE](MODULE.bazel),
SDK-owned runtime initialization and explicit ESP32-C6 Bazel settings. For acquiring the rules,
adapting the development override and provisioning Python/tools, follow
[standalone setup](../../../../../../docs/migration.md). Return to the [example catalog](../../../../README.md) for other migration topics.
