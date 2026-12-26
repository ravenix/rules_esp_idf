# Separate signed TEE and app OTA payloads

This declares the original SDK
[tee_secure_ota](https://github.com/espressif/esp-idf/tree/v6.1/examples/security/tee/tee_secure_ota)
application with explicit imports of its local protocol and TEE OTA components.
MODULE explicitly acquires the protocol component's managed dependencies and
the secure subproject's JSON-generator dependency through separate catalogs.
The selected SDK source inventory supplies their original files without another
archive or source copies. Independent app, TEE and bootloader configurations
select the same declared defaults; none inherits a mutable sdkconfig.

Provide a local development `release.pem` using the selected SDK's
`espsecure generate-signing-key --version 2 release.pem`, then build
`bazel build //:app_payload //:tee_payload`. The key stays untracked.
Each default output is exactly its checked signed OTA BIN. `bazel build //:package`
additionally validates typed slots, the actual TEE table binding, signer identity
and native OTA initialization data. It creates no OTA server and flashes no device.
Wi-Fi input is interactive; deployment URLs and credentials remain operator inputs.

Each update payload can be requested alone. The full initial-flash package joins
both signed BINs with the bootloader, checked layout and native OTA initialization.
The arrows are artifact dependencies; requesting either output does not deploy it.

```mermaid
flowchart LR
  A["App signed OTA BIN"] --> AP["app_payload: standalone update"]
  T["TEE signed OTA BIN"] --> TP["tee_payload: standalone update"]
  A --> P["Checked initial package"]
  T --> P
  B["Independent signed bootloader"] --> P
  L["Actual table and native app/TEE OTA initialization"] --> P
```

This is declared example coverage. Consult the module testing guide for the
separately executed native TEE, signing and cache cases and their SDK limitations.
