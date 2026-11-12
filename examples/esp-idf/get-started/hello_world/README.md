# Hello World: make the application dependencies explicit

Start here to migrate a small ESP-IDF application. The original program prints
chip and heap information and restarts; this project changes its build declarations,
not its C source. It illustrates why translating only `SRCS` is not enough: the
original `main` component also receives implicit SDK requirements.

## Translate the two CMake entry points

1. Read the original project `CMakeLists.txt` and `main/CMakeLists.txt`, linked below.
   The project initializes ESP-IDF; the component registers `hello_world_main.c`
   and a private `spi_flash` requirement. The empty include directory adds no
   application header interface.
2. In `MODULE.bazel`, select SDK 6.1 and import its existing source repository as
   `esp_idf_example_sources`. Keep Python/runtime/toolchain setup in this project.
   Referencing original file labels avoids copying the program or downloading
   another example archive.
3. In `BUILD.bazel`, put the original file in `application.srcs`. Translate
   `PRIV_REQUIRES spi_flash` to `application.local_deps`. Add the system, hardware,
   FreeRTOS and heap interfaces used by this source, plus VFS and the selected
   UART/USB console drivers. CMake's special `main` scope is now explicit.
4. Use the SDK-default Kconfig selection of `partitions_singleapp.csv` and bind
   `application` on `configuration.components`. There is no local sdkconfig copy:
   this application uses the selected SDK's defaults.
5. `image` selects ESP32-C6. `factory_partition` assigns that image to `factory`;
   `bootloader_partition` assigns the separately built SDK bootloader. `package`
   publishes both and the bound partition table.

The component has no application header API, so its requirements use `local_deps`.
They remain link dependencies without becoming an exported compile interface.
Building `application` alone exposes a declaration; `image` owns compilation.

## Build and inspect

```sh
bazel build //:package

# Optional development operation: writes the complete package to this device.
bazel run @example_sdk//tools:flash \
  --@rules_esp_idf//tools:package=//:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0
```

The package publishes `factory_partition.bin`, `.elf` and `.map` beneath its output
directory. Use the map to relate the program's SDK calls to retained libraries.
The standard bootloader uses the original SDK project entry; this application's
CMake files are migration references and are not imported.

## Source and project setup

[Original project CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/get-started/hello_world/CMakeLists.txt) and [main component CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/get-started/hello_world/main/CMakeLists.txt)
are migration references for the SDK 6.1 files selected here. The [BUILD](BUILD.bazel)
contains the complete native declarations. This directory owns its [MODULE](MODULE.bazel),
SDK-owned runtime initialization and explicit ESP32-C6 Bazel settings. For acquiring the rules,
adapting the development override and provisioning Python/tools, follow
[standalone setup](../../../../docs/migration.md). Return to the [example catalog](../../README.md) for other migration topics.
