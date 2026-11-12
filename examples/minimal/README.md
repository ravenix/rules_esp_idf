# Start a native ESP-IDF project

This project builds the owned `main.c` with SDK 6.1-beta1 and ESP32-C5. Use it as a
small starting point when your application has no existing CMake migration to
explain. For original upstream applications, choose a topic from the
[ESP-IDF migration catalog](../esp-idf/README.md).

1. `MODULE.bazel` selects the SDK and constrained Python runtime, binds execution
   tools and registers their toolchains. Its development `local_path_override`
   points at this rules checkout; when copying the project, select version
   `0.0.0` through `git_override` from `ravenix/rules_esp_idf` as shown in the
   [consumer setup guide](../../docs/migration.md).
2. `application` declares `main.c` and its SDK requirements. Put implementation-only
   requirements in `local_deps` when exposing a component interface to callers.
   `configuration_project` declares partitions.csv through cmake_inputs;
   config defaults select its logical path through native Kconfig.
3. `configuration` binds application, SDK, original owned defaults and
   the native Kconfig-selected layout. `image` supplies the explicit chip context. The project
   `.bazelrc` also sets that context for direct configuration-target builds.
4. `bootloader_configuration_project` directly imports the original SDK bootloader
   using public source Files. Its config consumes sdkconfig.defaults independently;
   native CMake determines its project name and version.
5. `factory_partition` and `bootloader_partition` assign the two images to the
   named CSV regions, with mandatory bounds checks. The app uses its own layout;
   the bootloader explicitly selects the app image as its layout context. `package` publishes their
   byte-preserving payloads and one partition table with flash metadata.

```sh
bazel build //:package

# Optional development operation: writes the complete package to this device.
bazel run @example_sdk//tools:flash \
  --@rules_esp_idf//tools:package=//:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0
```

The first command provisions its declared dependencies and builds the package.
No preparatory configure/generation command is required. The normal targets are
available to wildcard builds; the module-owned flash command is invoked explicitly.
No flash rule belongs in this project's BUILD file.
For full setup and API details, read [the standalone guide](../../docs/migration.md).

`console_dependencies` groups the explicit SDK component descriptors through
`esp_idf_dependency_group`. The group owns no compilation or archive. An application can
alternatively depend on `@example_sdk//:components` to select all SDK components
available in its configured context.
