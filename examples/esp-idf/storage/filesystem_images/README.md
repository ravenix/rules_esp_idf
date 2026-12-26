# Native SPIFFS and FATFS images

`bazel build //:images` requests three independent data producers without firmware
compilation: SPIFFS, raw FATFS and wear-levelling FATFS with explicit UTC metadata.
Edit a declared file under `spiffs/` or `fatfs/` to rebuild its own image. The
wear-levelling producer preserves the declared 2000-01-01 UTC timestamp instead
of reading host ctime. No filesystem image is checked in.

The native functions correspond to the ESP-IDF
[SPIFFS](https://github.com/espressif/esp-idf/tree/v6.1/examples/storage/spiffs),
[FATFS generation](https://github.com/espressif/esp-idf/tree/v6.1/examples/storage/fatfs/fatfsgen)
and [wear levelling](https://github.com/espressif/esp-idf/tree/v6.1/examples/storage/wear_levelling)
examples. Adding these producers to a package uses their native flash registrations.
