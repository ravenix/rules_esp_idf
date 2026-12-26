# Independent ESP-TEE image

`bazel build //:package` compiles the original SDK tee_basic application, its
custom secure service, an independent SDK TEE image and the SDK bootloader.
`bazel build //:tee_image` requires the app configuration's table, without
compiling the app. Each configuration selects its own defaults and backend. The explicit local
profile reserves 64 KiB before the table: SDK 6.1's observed 26,000-byte TEE
bootloader exceeds the default 24 KiB region. All offsets are still generated
by the SDK from its original CSV; placement checks stay active.
The service YAML is an explicit shared interface input; no SDK tree is modified.

The full `:sources` label is an explicit SDK inventory, reused from the selected
SDK without acquiring another archive. It preserves the original example's
relative CMake includes. The custom service implementation remains SDK-owned.

[Original tee_basic](https://github.com/espressif/esp-idf/tree/v6.1/examples/security/tee/tee_basic)
and [TEE secure OTA](https://github.com/espressif/esp-idf/tree/v6.1/examples/security/tee/tee_secure_ota)
show the runtime APIs. A secure-OTA deployment adds the latter's declared network
inputs and SDK defaults, selects `signing_keys` on each `esp_idf_image` and
places the independent images into their TEE/app OTA slots. Device/network
credentials are supplied outside committed defaults.
