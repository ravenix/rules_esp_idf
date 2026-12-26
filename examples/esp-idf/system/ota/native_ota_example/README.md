# Native OTA: certificate embedding and explicit flash placements

This migration declares the original OTA client as native Bazel components. It
shows how a PEM resource, an application image, factory/OTA placements and an
initial OTA-data payload participate in a package without importing the application
CMake project.

## Translate the original application

1. The original project initializes ESP-IDF and requests a minimal component build.
   Its main component registers `native_ota_example.c` with private HTTP-client,
   app-update, NVS, GPIO, netif and Wi-Fi requirements. Reference the source in
   `application.srcs`; express those requirements and the selected console/log
   interfaces in `local_deps`.
2. The original component obtains the project directory to locate
   `server_certs/ca_cert.pem` for TEXT embedding. The `server_ca`
   `esp_idf_embed` target with mode = "text" points directly at that original File and fixes
   `logical_name = "ca_cert.pem"`. Add it to `application.local_deps`.
   The generated `_binary_ca_cert_pem_start/end` symbols retain the expected
   terminating NUL; the length symbol excludes it. This PEM is separate from an
   SDK-generated trust bundle, although both use the common embedding backend.
3. Replace the application's SDK-relative `protocol_examples_common` manifest
   path with the explicit native `connection` dependency. Declare its five base/
   Wi-Fi sources in `srcs`, the five original public include-directory headers
   in `hdrs`, `includes = ["include"]` and the original manifest. The public
   directory includes upstream's `example_common_private.h`; its name does not
   change the original INCLUDE_DIRS contract. The rule resolves external search
   paths internally. `esp_netif` is public; implementation requirements remain
   in `local_deps`, and no private include directory is needed. The connection profile excludes
   Ethernet, Thread, PPP and console-command implementations; enabling those needs
   matching sources and requirements.
4. Bind the original application/connection Kconfig files directly. Their env_caps
   includes are declared SDK inputs and need no rewritten Kconfig copies.
5. Apply the original OTA `sdkconfig.defaults` first. It selects the two-OTA table
   and 4 MiB flash. The small `sdkconfig.bazel.defaults` adds only interactive
   Wi-Fi credentials and the firmware URL from stdin. It duplicates no flash or
   partition settings and contains no device/server-specific values.

## Define the publication layout

`image` is built once. `factory_partition` and `ota_0_partition` place that same
image in two named application slots. The app_update component's native
blank_ota_data target produces initialization for the configured OTA-data region.
The package imports its command and flash placement automatically and publishes
native/ota_data_initial.bin alongside the separate SDK bootloader and one
configuration-owned partition table. A full package flash writes those initial
OTA-data bytes; publishing a standalone application image does not.

The original BIN feeds both placement checks without another compilation. The
package joins those explicit entries with the bootloader, table and native OTA
initialization; those publication inputs are absent from a standalone OTA BIN.

```mermaid
flowchart LR
  I["One compiled application BIN"] --> F["factory_partition check"]
  I --> O["ota_0_partition check"]
  F --> P["Explicit package"]
  O --> P
  B["Independent SDK bootloader"] --> P
  N["Config-owned table and OTA initialization"] --> P
```

The declared Wi-Fi/debug publication profile derives three `0x140000` application
slots from the original two-OTA CSV through `example_partitions.bzl`. The final
slot ends at `0x3d0000`, within 4 MiB. Size, alignment and overlap checks remain
active. This layout is a profile deviation, not proof that native Bazel needs
larger partitions than original CMake.

Returning to the original 1 MiB slots requires the matched size comparison in
[the validation guide](../../../../../docs/testing/examples.md#ota-size-equivalence). SDK-native components
use SDK-derived optimization; this example does not silently force size flags.
The original OTA `sdkconfig.ci` requests size optimization and TLS-client-only,
but also switches to Ethernet and changes OTA checks. It is not used as an
unqualified replacement for this Wi-Fi profile.

## Build

```sh
bazel build //:package

# Optional development operation: writes the complete package to this device.
bazel run @example_sdk//tools:flash \
  --@rules_esp_idf//tools:package=//:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0
```

This prepares the initial flash package. It does not perform a network update.
Publishing the same image in factory and OTA_0 demonstrates explicit placements;
your deployment may choose a different set of package entries.

## Source and project setup

[Original project CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/system/ota/native_ota_example/CMakeLists.txt) and [main component CMake](https://github.com/espressif/esp-idf/blob/v6.1/examples/system/ota/native_ota_example/main/CMakeLists.txt)
are migration references for the SDK 6.1 files selected here. The [BUILD](BUILD.bazel)
contains the complete native declarations. This directory owns its [MODULE](MODULE.bazel),
SDK-owned runtime initialization and explicit ESP32-C6 Bazel settings. For acquiring the rules,
adapting the development override and provisioning Python/tools, follow
[standalone setup](../../../../../docs/migration.md). Return to the [example catalog](../../../README.md) for other migration topics.
