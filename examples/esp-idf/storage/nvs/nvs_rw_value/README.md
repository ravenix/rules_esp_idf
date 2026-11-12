# NVS: connect a component requirement to its data partition

This example reads and updates a value in non-volatile storage. Its migration
shows two independent requirements: the source needs the NVS SDK interface, and
the published firmware needs a table containing the data partition that NVS opens.
A successful link alone does not establish the latter.

## From CMake registration to BUILD declarations

1. The original `main/CMakeLists.txt` registers `nvs_value_example_main.c`, marks
   `nvs_flash` as a private requirement and uses the current component directory
   as an include directory. There are no application headers to expose here.
2. Reference that original source in `application.srcs`. Put `@example_sdk//components:nvs_flash`
   in `local_deps`; add the log/VFS/console-driver interfaces needed by this program.
   No `esp_idf_import_component` or imported application project is involved.
3. Reference the SDK's original `partitions_singleapp.csv` through
   the native Kconfig-selected table. That table includes `nvs`; copying its rows into
   this repository would create a second owner for the layout.
4. Bind the component in `configuration`, then use `image(chip = "esp32c6")`.
   No example-specific defaults file is needed for the original NVS calls.
5. Place the image with `factory_partition`, build the standard SDK bootloader
   independently, and collect both placements in `package`.

`local_deps` retains the NVS link closure but does not make NVS headers part of an
application interface for other components. Partition names describe placement;
validation of image sizes and table consistency is still mandatory.

## Build

```sh
bazel build //:package

# Optional development operation: writes the complete package to this device.
bazel run @example_sdk//tools:flash \
  --@rules_esp_idf//tools:package=//:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0
```

This prepares firmware artifacts. It does not execute the NVS read/write sequence
on a device or preserve a device's existing storage across a flashing operation.
For a custom data layout, declare a CSV through configuration cmake_inputs and select it through Kconfig and keep its `nvs`
partition consistent with the application configuration.

## Source and project setup

[Original project CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/storage/nvs/nvs_rw_value/CMakeLists.txt) and [main component CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/storage/nvs/nvs_rw_value/main/CMakeLists.txt)
are migration references for the SDK 6.1 files selected here. The [BUILD](BUILD.bazel)
contains the complete native declarations. This directory owns its [MODULE](MODULE.bazel),
SDK-owned runtime initialization and explicit ESP32-C6 Bazel settings. For acquiring the rules,
adapting the development override and provisioning Python/tools, follow
[standalone setup](../../../../../docs/migration.md). Return to the [example catalog](../../../README.md) for other migration topics.
