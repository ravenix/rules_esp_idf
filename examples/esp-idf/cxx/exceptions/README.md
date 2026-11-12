# C++ exceptions: migrate configuration together with the source

The program exercises C++ exception handling. The interesting migration step is
the exception runtime configuration: translating a `.cpp` source list without
its sdkconfig settings would produce a different application contract.

## Preserve the original exception setup

1. The original component CMake registers `exception_example_main.cpp`. Reference
   that file directly in `application.srcs`; its suffix selects C++ compilation.
   There is no need to wrap the source in a host-built C++ archive.
2. The original `sdkconfig.defaults` enables C++ exceptions and sets the emergency
   exception pool to 1024 bytes. Reference that exact file in
   `configuration.defaults`, rather than repeating its settings locally or adding
   an isolated `-fexceptions` compiler flag.
3. Make the SDK's `cxx` requirement explicit in `application.local_deps`, together
   with the logging/VFS/console interfaces. These requirements supply this
   component's compile/link environment without exporting it.
4. Bind the original single-app partition CSV, SDK and native application to
   `configuration`. The image selects ESP32-C6 and receives the SDK-derived C++
   flags. This example does not impose a separate `cxx_standard` override.
5. `factory_partition` and `bootloader_partition` provide the entries of `package`.
   The bootloader config independently consumes its declared defaults and retains
   its original SDK project entry.

## Build

```sh
bazel build //:package

# Optional development operation: writes the complete package to this device.
bazel run @example_sdk//tools:flash \
  --@rules_esp_idf//tools:package=//:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0
```

Changing the original effective exception settings is a configuration change and
can rebuild SDK code as well as the application. A source-body edit in a separate
application repository has a narrower boundary. These original files belong to
the selected SDK, whose complete source inventory is a Configure input.

## Source and project setup

[Original project CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/cxx/exceptions/CMakeLists.txt) and [main component CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/cxx/exceptions/main/CMakeLists.txt)
are migration references for the SDK 6.1 files selected here. The [BUILD](BUILD.bazel)
contains the complete native declarations. This directory owns its [MODULE](MODULE.bazel),
SDK-owned runtime initialization and explicit ESP32-C6 Bazel settings. For acquiring the rules,
adapting the development override and provisioning Python/tools, follow
[standalone setup](../../../../docs/migration.md). Return to the [example catalog](../../README.md) for other migration topics.
