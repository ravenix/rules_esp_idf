# Wi-Fi station: migrate Kconfig and the component manifest

This application initializes Wi-Fi, registers event handlers and connects as a
station. It demonstrates why a native migration must carry configuration and
manifest provenance alongside the C source.

## Reconstruct the application declaration

1. The original component registers `station_example_main.c` with private
   `esp_wifi` and `nvs_flash` requirements. Put the source in `application.srcs`
   and the requirements in `local_deps`. Also declare event, network-interface,
   FreeRTOS, log and selected console dependencies that the original `main`
   environment made available.
2. Bind the original `main/Kconfig.projbuild` as `project_kconfigs`. Its station
   settings are project configuration definitions, not compiler options and not
   a reason to import the original CMake project.
3. Retain the original `main/idf_component.yml` through the MODULE-level
   `components.sources` registration and `@example_components//:components`.
   Its real File label comes from the existing SDK source repository. The catalog
   knows available requirements before BUILD selects the active chip/Kconfig graph.
4. Reference the original `sdkconfig.defaults` in `configuration.defaults` and
   the SDK single-app CSV in the native Kconfig-selected layout. These files remain upstream-owned.
5. `image` selects ESP32-C6; explicit factory and bootloader placements form
   `package`. The application uses native components throughout.

The fixed ESP32-C6 profile registers the manifest with downloads disabled. That is
an explicit bound on available managed dependencies, not a promise that other
chips or newly enabled manifest branches can build without additional provisioning.
Do not remove the manifest simply because its selected branch needs no download.

## Build and configure your deployment

```sh
bazel build //:package

# Optional development operation: writes the complete package to this device.
bazel run @example_sdk//tools:flash \
  --@rules_esp_idf//tools:package=//:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0
```

Use your own untracked/defaults input for deployment credentials; keep those values
out of the reusable example. The original SDK example placeholders remain in the
external source. Building the package does not connect a device to a network.

## Source and project setup

[Original project CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/wifi/getting_started/station/CMakeLists.txt) and [main component CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/wifi/getting_started/station/main/CMakeLists.txt)
are migration references for the SDK 6.1 files selected here. The [BUILD](BUILD.bazel)
contains the complete native declarations. This directory owns its [MODULE](MODULE.bazel),
SDK-owned runtime initialization and explicit ESP32-C6 Bazel settings. For acquiring the rules,
adapting the development override and provisioning Python/tools, follow
[standalone setup](../../../../../docs/migration.md). Return to the [example catalog](../../../README.md) for other migration topics.
