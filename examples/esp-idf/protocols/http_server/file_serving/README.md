# HTTP file serving: separate resources from component declarations

This example serves files from SPIFFS and embeds a favicon and upload page. It
combines three native application sources, a shared connection component,
configuration inputs, resources and an original custom partition table.

## Translate the application component

1. The original `main/CMakeLists.txt` registers `main.c`, `file_server.c` and
   `mount.c`. List those exact original File labels and the internal
   `file_serving_example_common.h` in `application.srcs`. Only the C Files become
   translation units. The shared header is used within this application, so it
   exports no public header or directory. Quoted includes resolve beside the
   original source Files; no extra local search directory is necessary for this
   use of the original `INCLUDE_DIRS "."`.
2. Translate the private FATFS, event, VFS, netif, NVS, SPIFFS and HTTP-server
   requirements to `local_deps`. Keep log and the selected console drivers explicit.
   A source list does not reconstruct CMake's implicit SDK `main` scope.
3. The original `EMBED_FILES` contains `favicon.ico` and `upload_script.html`.
   Create the `favicon` and `upload_page` `esp_idf_embed` targets, both in BINARY
   mode, and put them in `application.local_deps`. HTML is intentionally BINARY
   here: changing it to TEXT would change its end-symbol length.

```starlark
esp_idf_embed(
    name = "upload_page",
    src = "@esp_idf_example_sources//:examples/protocols/http_server/file_serving/main/upload_script.html",
    mode = "binary",
    logical_name = "upload_script.html",
)
```

The logical name preserves the `_binary_upload_script_html_start/end` names used
by the original C program. The image owns generation and SDK ASM compilation.

## Translate the connection and configuration inputs

4. Declare `protocol_examples_common` as the native `connection` component. Its
   five base/Wi-Fi sources replace the original application's SDK-relative local
   manifest dependency with an explicit `:connection` edge. Export its include
   directory through `includes = ["include"]` and its five original include
   headers through `hdrs`, matching the original public INCLUDE_DIRS contract
   (including the upstream-named `example_common_private.h`). The rule resolves
   the external directory internally. Export the `esp_netif` requirement; keep
   implementation requirements in `local_deps`. There is no PRIV_INCLUDE_DIRS
   declaration to reproduce.
   Register its original manifest to retain the managed Ethernet-helper catalog
   and configuration definitions. Candidate acquisition can exceed the active build.
5. Reference the original connection and application `Kconfig.projbuild` files.
   Their SDK-relative includes now resolve inside the explicitly selected SDK;
   no generated Kconfig copy or include-path rewrite is needed.
6. Apply original `sdkconfig.defaults`, followed by original `sdkconfig.ci.spiffs`.
   The latter requests Wi-Fi credentials from stdin. This also disables the
   connection console-command source through its Kconfig dependency. The declared
   native connection profile covers Wi-Fi; enabling Ethernet, Thread, PPP or console
   commands requires their matching original sources and dependencies.
7. Reference `partitions_example.csv` directly. Its factory and SPIFFS regions
   occupy the original 2 MiB layout; no local CSV or flash-size override is needed.
   Publish the application and SDK bootloader using the named partition targets.

## Build

```sh
bazel build //:package

# Optional development operation: writes the complete package to this device.
bazel run @example_sdk//tools:flash \
  --@rules_esp_idf//tools:package=//:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0
```

A separately rebound favicon edit changes its embedding producer and dependent
compilation/linking. Conservative include scopes can also retain the payload as
an input of an application unit. Editing the original SDK tree can additionally
rerun Configure. Neither path promises exactly one compiler action.

## Source and project setup

[Original project CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/protocols/http_server/file_serving/CMakeLists.txt) and [main component CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/protocols/http_server/file_serving/main/CMakeLists.txt)
are migration references for the SDK 6.1 files selected here. The [BUILD](BUILD.bazel)
contains the complete native declarations. This directory owns its [MODULE](MODULE.bazel),
SDK-owned runtime initialization and explicit ESP32-C6 Bazel settings. For acquiring the rules,
adapting the development override and provisioning Python/tools, follow
[standalone setup](../../../../../docs/migration.md). Return to the [example catalog](../../../README.md) for other migration topics.
