# Plugins: preserve registration-only objects and linker sections

These plugins register themselves through constructors and descriptors collected
by a linker fragment. A naive static-library migration can link successfully while
silently losing every plugin. This example preserves both object retention and
the descriptor section layout.

## Translate each component's CMake contract

1. The original `plugins` component registers `plugins.c`, exports its `include`
   directory and supplies `linker.lf` through `LDFRAGMENTS`. The native `plugins`
   target declares `plugins.c` in `srcs`, `plugins_api.h` in `hdrs`,
   `includes = ["include"]` and the `linker_fragments` File. The rule internally
   projects `include` through the declared external header to the actual Bazel
   search directory; no execpath expression is needed. Header membership alone
   exports no directory. The fragment stays an upstream-owned link input.
2. `plugin_hello` and `plugin_nihao` register separate original sources with
   private requirements on `plugins` and `WHOLE_ARCHIVE`. Translate those to
   `local_deps = [":plugins"]` and `alwayslink = True` on each plugin component.
   The API header is available for compiling the plugin but is not re-exported
   by it. The API component remains independently available to the application.
3. The application explicitly depends on `plugins` and both plugin components,
   plus the selected log/VFS/console interfaces. These are local requirements:
   they support this main program rather than an exported application library.
4. Bind the original single-app table and native graph to `configuration`. The
   image's link stage supplies the fragment to the SDK's ldgen invocation and
   scopes whole-archive retention to the requesting plugin archives.
5. Publish the image with the standard factory and SDK-bootloader placements.
   No original application/component CMake entry is imported.

## Build and inspect registration

```sh
bazel build //:package

# Optional development operation: writes the complete package to this device.
bazel run @example_sdk//tools:flash \
  --@rules_esp_idf//tools:package=//:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0
```

The ELF should retain both greeting functions and both self-registration functions.
`_plugins_array_start`/`_plugins_array_end` delimit two descriptors. Retaining
constructor objects and retaining descriptor sections are related but distinct
obligations; `alwayslink` does not replace the linker fragment.

A separately rebound fragment edit affects link planning/ldgen and linking without
recompiling component sources when their projected inputs are unchanged. The
integration probe uses a private copy for that mutation, never the shared SDK tree.

## Source and project setup

[Original project CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/build_system/cmake/plugins/CMakeLists.txt) and [main component CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/build_system/cmake/plugins/main/CMakeLists.txt)
are migration references for the SDK 6.1 files selected here. The [BUILD](BUILD.bazel)
contains the complete native declarations. This directory owns its [MODULE](MODULE.bazel),
SDK-owned runtime initialization and explicit ESP32-C6 Bazel settings. For acquiring the rules,
adapting the development override and provisioning Python/tools, follow
[standalone setup](../../../../../docs/migration.md). Return to the [example catalog](../../../README.md) for other migration topics.
