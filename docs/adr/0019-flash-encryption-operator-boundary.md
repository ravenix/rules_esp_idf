# 0019: Plaintext Packages And Operator Flash Encryption

Status: Accepted

## Context

ESP-IDF emits plaintext images even when flash encryption is enabled. Its native
`encrypted` flash registration describes download handling, while partition CSV
flags and implicit app/system/OTA/NVS-key rules describe encryption at rest.
NVS encryption is a separate format. A device key or serial port must not become
an image/package action input or invalidate firmware compilation.

## Decision

Resolved BUILD configuration projects an optional encryption policy into the
existing physical table descriptor. SDK partition enums identify implicitly
protected data types, including TEE OTA metadata. SDK key choices select the
allowed key sizes and XTS/ESP32 scheme. Ambiguous choices and unsupported schemes
fail. Plain descriptor/manifest bytes remain unchanged when encryption is off.

Checked plaintext packages include only public mode, scheme, key encoding,
per-offset selection, region limits and exact payload SHA-256 digests. Native development registrations retain
`ALWAYS_PLAINTEXT`; release/offline placement uses the resolved physical policy.
Partition and package checks revalidate policy, binary sizes and provenance.
There is no device key, device identity, port or key hash in generic artifacts.

Each SDK independently exposes `//tools:encrypted-flash` and `//tools:encrypt`.
Encrypted download requires the development policy and sends the SDK-selected
subset through esptool `--encrypt-files`. Offline encryption accepts an existing
operator-local key and a new output directory as program arguments, consumes the
checked package, and invokes SDK espsecure. It publishes only a complete separate
deployment, retaining plain files and marking ciphertext state. Both operator paths recheck actual runfiles against the prepared hashes before
encryption or hardware access. Output padding must fit the checked region; the
separate ciphertext manifest records hashes of its actual transformed files. The adapter does not burn eFuses or provision keys.
Key-manager deployments require a separate native provisioning contract; the
current offline command accepts the explicitly bound eFuse key encodings.

Encrypted download and offline encryption consume different operator inputs.
After package validation, the chosen entry determines which path applies: the
release-mode rejection belongs to encrypted download, while the offline path
uses a local key and a new deployment directory. These edges do not feed a device
key back into build actions.

```mermaid
flowchart TD
  P["Checked plaintext package"] --> V["Recheck payload hashes and policy"]
  V --> C{"Explicit operator entry"}
  C -->|"encrypted-flash"| M{"SDK development policy?"}
  M -->|"yes"| E["esptool: exact encrypted-file subset"]
  M -->|"release mode"| X["Reject before hardware access"]
  C -->|"encrypt"| O["Offline SDK encryption and bounds checks"]
  K["Operator-local key and new output directory"] --> O
  O --> D["Atomic ciphertext deployment and manifest"]
```

The offline entry and SDK runtime capability are independent of productive
compiler/generator/security action runtimes. They reuse the selected live locked
Python snapshot and operator normalization. Device keys are read only after the
operator command starts; no new Bazel settings or private caches exist. Ordinary
flash remains available for initial plaintext/first-boot encryption. No device
state is inferred, and ciphertext deployments are not fed back into image actions.

## Validation

SDK interoperability tests encrypt/decrypt temporary inputs, preserve explicitly
plain regions, reject oversized ciphertext and prevent partial publication.
Operator argument tests intercept esptool before hardware and verify the exact
subset; release-mode encrypted download fails before device access. Actual
hardware encryption, provisioning and boot acceptance require separate authorized
hardware validation. See `docs/testing.md` for executed SDK/cache coverage.
