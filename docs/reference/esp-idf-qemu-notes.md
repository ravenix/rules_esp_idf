# QEMU Support Status

[Documentation](../README.md) · [Feature status](esp-idf-support.md#unsupported-or-partial-workflows) · [Public API](esp-idf-api.md)

QEMU/device simulation is **not yet supported**. It is not a deliberately excluded
feature. The repository provides no QEMU test rule, MODULE acquisition tag,
simulator operator command or emulator runtime/provider. Ordinary SDK toolset
selection covers compiler/CMake/Ninja capabilities and does not acquire an
emulator capability.

`esp_idf_package` publishes checked deployment packages. It does not expose a
simulator flash image, mutable emulator/eFuse state or a guest console test
harness. Existing SDK flash/encryption/provisioning commands target their
explicit local operator workflows and do not start a simulator.

No QEMU integration or simulator validation is implemented or executed here.
Native SDK build/cache evidence and mocked or virtual-eFuse operator checks
remain their own evidence levels; they do not establish simulator execution or
physical hardware acceptance. See the
[SDK QEMU guide](https://docs.espressif.com/projects/esp-idf/en/v6.1/esp32/api-guides/tools/qemu.html)
for the upstream tooling context.
