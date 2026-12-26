# Signed images and data

Create a local RSA-3072 development key using your selected SDK's
`espsecure generate-signing-key --version 2 release.pem`, then build
`bazel build //:ota_payload --output_groups=esp_idf_binary` or
`bazel build //:package`. The key is ignored by Git.
Use a release key provided through your own secret provisioning for deployment.
`ota_payload` selects integrated signing. Its `esp_idf_binary` group publishes
exactly the verified app BIN; DefaultInfo also includes ELF/map. The BIN request
does not demand a bootloader or initial OTA data. `package` checks final signed sizes and signer
consistency for the app, bootloader and data partition.

For OTA-only verification, replace Secure Boot defaults with the SDK's
`SECURE_SIGNED_APPS_NO_SECURE_BOOT` and
`SECURE_SIGNED_ON_UPDATE_NO_SECURE_BOOT`, and remove `signing_keys` from the
bootloader image. The app/data signing declarations stay the same.

For flash encryption, explicitly select `SECURE_FLASH_ENC_ENABLED` and the SDK
mode in defaults. The package stays plaintext. SDK commands `//tools:encrypted-flash`
and `//tools:encrypt` provide separate development-download and offline-encryption
flows; see the public build reference. Device keys never enter this BUILD file.

Upstream references:
[security feature configuration](https://github.com/espressif/esp-idf/tree/v6.1/examples/security/security_features_app),
[signed OTA](https://github.com/espressif/esp-idf/tree/v6.1/examples/system/ota/simple_ota_example),
[signed data](https://github.com/espressif/esp-idf/tree/v6.1/examples/system/ota/partitions_ota)
and [flash encryption](https://github.com/espressif/esp-idf/tree/v6.1/examples/security/flash_encryption).
No device is flashed by building these targets.
