# Multiple configurations: select implementations without shared mutable state

This program has development and production implementations of the same function.
The original CMake project places sdkconfig in its build directory so variants
can coexist. Bazel represents that isolation as separate configuration and image
owners instead of a shared mutable build directory.

## Translate the source conditions

1. The original main component registers `multi_config_example_main.c`, then adds
   `func_dev.c` or `func_prod.c` with conditional `target_sources` calls.
   Keep the main source in `application`; declare `dev_implementation` and
   `prod_implementation` separately. Declare `func.h` as an internal additional
   File in each target's `srcs`, including the application. Only the C Files
   compile; the common function declaration exports no library interface.
   Their quoted includes resolve beside the original source Files, so the original
   INCLUDE_DIRS dot entry needs no additional search path or public header export.
2. Wrap the implementation declarations in `dev_selected` and `prod_selected`
   `esp_idf_dependency_group` targets. Their kconfig_conditions use
   esp_idf_kconfig.equals with the original
   `EXAMPLE_FUNC_IMPL_DEV` and `EXAMPLE_FUNC_IMPL_PROD` Kconfig values. Put the
   wrappers in `application.local_deps`; do not use an analysis-time `select()`
   to read an sdkconfig that will only exist after execution.
3. Bind the original `main/Kconfig.projbuild` to the application. Inactive
   implementations contribute neither compiler/archive actions nor interfaces.

## Translate the configuration variants

4. `configuration` uses original `sdkconfig.defaults`. `production_configuration`
   lists the same base file, then original `sdkconfig.defaults.prod_common` and
   `sdkconfig.defaults.prod1`, in that order. No settings are copied or generated
   from a previous build. Both configurations explicitly own their component roots,
   SDK, partition table and project identity.
5. `image` and `production_image` select ESP32-C6 and bind their corresponding
   configurations. They own separate artifacts even where SDK/machine settings
   coincide. This example does not promise cross-image object sharing.
6. The standard `package` publishes the development image at `factory_partition`
   with its matching SDK bootloader. The production image is an additional build
   target, not an implicit replacement in that package.

## Build both variants

```sh
bazel build //:package //:production_image

# Optional development operation: writes the complete package to this device.
bazel run @example_sdk//tools:flash \
  --@rules_esp_idf//tools:package=//:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0
```

Inspect the two maps/ELFs to see which implementation was selected. Changing a
configuration file can affect the SDK and application; editing a separately
provided implementation body preserves Configure when its declarations are equal.
The original SDK files themselves remain conservative SDK Configure inputs.

## Source and project setup

[Original project CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/build_system/cmake/multi_config/CMakeLists.txt) and [main component CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/build_system/cmake/multi_config/main/CMakeLists.txt)
are migration references for the SDK 6.1 files selected here. The [BUILD](BUILD.bazel)
contains the complete native declarations. This directory owns its [MODULE](MODULE.bazel),
SDK-owned runtime initialization and explicit ESP32-C6 Bazel settings. For acquiring the rules,
adapting the development override and provisioning Python/tools, follow
[standalone setup](../../../../../docs/migration.md). Return to the [example catalog](../../../README.md) for other migration topics.
