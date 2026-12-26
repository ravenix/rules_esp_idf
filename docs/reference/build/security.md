# Signing, encryption and independent TEE

[Documentation](../../README.md) · [Topic index](../esp-idf-build.md)

Commands use the module root unless a consumer workspace is explicitly specified.

### Explicit Signed Artifacts

`esp_idf_image(signing_keys = [...])` signs its converted BIN using the SDK-selected
scheme; `esp_idf_partition(src = ..., signing_keys = [...])` signs a regular data
File using the key binding's explicit version. Image DefaultInfo contains the
original ELF/map and selected verified BIN; data placement DefaultInfo remains its
validation. `esp_idf_binary` selects the verified BIN alone, and
`esp_idf_signature_evidence` exposes public keys/evidence. `esp_idf_elf` stops
before signing. Both interfaces require `esp_idf_signing_key` targets. Example
declarations:

```starlark
esp_idf_image(name = "image", config = ":configuration", chip = "esp32c5",
              signing_keys = ["//keys:release_key"])
esp_idf_partition(name = "storage_partition", src = "storage.bin",
                  layout = ":image", partition = "storage",
                  signing_keys = ["//keys:release_key"])
esp_idf_partition(name = "storage_backup", src = ":storage_partition",
                  layout = ":image", partition = "backup")
```

The key label is an explicitly provisioned File outside version control; the rules
do not discover or generate release keys. Only sign actions receive private keys.
An independent SDK verification action publishes the final bytes and public evidence.
Security tools use a separate worker-selected runtime with the complete existing
SDK Python snapshot, without entering compiler/generator closures. Schemes are
SDK-selected for images and explicit for data. `skip_padding` is available only
for SDK V2 data signatures. RAM, double signing and applying a V1 app signature to
a V1 bootloader fail. SDK-randomized signatures have no fresh-build byte-identity
promise; unchanged/cached artifacts retain ordinary Bazel reuse.

For native SDK signing profiles, declare `esp_idf_signing_key(sdk, key, version,
logical_name)` and pass that target as `esp_idf_config(signing_key = ...)` and
`esp_idf_image(signing_keys = [...])`. The logical name must match native key selection.
Configure binds only that metadata and any V1-required public verification File;
it never reads private key contents. Native sign commands are interpreted as
explicit downstream requirements, not executed by the generic producer executor.
SDK signed-only size checks remain bound to the selected image through its actual
signature edge. The image owns unsigned conversion and separate signing and
verification actions; only the verified selected BIN enters publication. Profiles with automatic SDK signing disabled also remain
supported when signing uses an explicitly declared local private key File.
Private keys do not belong in project CMake resources. In the manual V1 profile,
`SECURE_BOOT_VERIFICATION_KEY` selects a public resource: declare the binding
target in the app project's `cmake_inputs` and use its logical output path, such
as `release_key/public_key.bin`. The SDK-resolved app verification resource must
select that binding's derived public File; a missing binding or different resource
is rejected. An independent SDK bootloader receives that
binding's public File through the native inherited CMake variable. No parent
application build or private Configure input is introduced. See
[ADR 0018](../../adr/0018-signed-artifact-boundaries.md).

#### Ordered local signers and package trust

`signing_keys` is ordered. V2 images and data can declare multiple local keys;
V1 app/table signatures and symmetric bootloader envelopes accept one. Each
additional signer appends through the SDK to the preceding owned intermediate.
Its action receives only that signer's private File, the previous bytes and the
compact recipe. One final verification checks every required public key, exact
signature count, unique signers and original payload/padding preservation.
Multi-key `skip_padding` is rejected. Capacity comes from the resolved chip's
`SOC_EFUSE_SECURE_BOOT_KEY_DIGESTS` and the selected SDK signature-sector format,
so a chip with one slot cannot inherit another chip's three-slot capacity.

`esp_idf_package(trusted_signing_keys = [...])` declares acceptable executable
and signed-table roots using separately extracted public Files. Every required
artifact signature must belong to that set and satisfy the resolved native
scheme/capacity. With no explicit trust set, executable keys must still agree.
Independent ordinary data keys do not join executable trust. This proves host
publication consistency, not eFuse provisioning, revocation or hardware boot.

For several signing variants of one compile/conversion owner, declare an unsigned
`esp_idf_image(config = ..., chip = ...)`, then select it through
`esp_idf_image(base = ":unsigned_image", chip = ..., signing_keys = [...])`.
Exactly one of `config` and `base` is allowed. A base must be an unsigned typed
image and a variant must request signing; SDK/chip/native-primary-key checks
remain in force. A variant forwards the original ELF/map and compilation/layout
providers, registering only its own security stages. It introduces no second
compile, archive, link or conversion owner. Separate config-based image targets
remain separate owners, even if they happen to select identical keys.

#### Local keys and excluded external signing

External signing **will not be implemented**. This includes HSM/PKCS#11, remote
signing services and importing independently signed outputs as verified typed
artifacts. HSM keys are excluded even when the device is locally attached: these
interfaces require a private key File, not a key handle. The selected Bazel worker
receives that explicitly declared File under the normal execution/input contract.
The SDK configuration term "external signing" can instead mean disabling native
automatic signing; local-key signing through the rules remains supported in that
configuration. See the [scope decision](../../adr/0018-signed-artifact-boundaries.md#local-key-files-and-signing-scope).

<a id="native-secure-boot-v1-profile-limit"></a>

#### Native Secure Boot V1 table workflow

The configuration owns the unsigned semantic table and independently signed,
SDK-verified deployment bytes. The recognized native ECDSA table producer binds
its exact source, output, version and logical key; it does not execute through
the generic generator. `esp_idf_package` selects verified deployment bytes while
placement/layout checks retain the unsigned descriptor/hash. Final table size and
its signature source/SDK/chip/key evidence are rechecked before publication.

`SECURE_SIGNED_APPS_ECDSA_SCHEME` requires the V1 table signature even when
`SECURE_BOOT_BUILD_SIGNED_BINARIES` disables native automatic signing. Bind the
local key with `esp_idf_config(signing_key = ...)` and select image signing
explicitly. A missing required table signature is an error, not an unsigned
publication alternative. `esp_idf_partition_table` requests semantic layout only;
`esp_idf_deployment_partition_table` requests the selected deployment File, with
no firmware compilation. The configuration's signature-evidence group exposes
the table's public proof. These outputs do not enter configuration/compile inputs.

The BUILD-resolved policy routes the private-key signing template. If this V1
binding does not select ECDSA table signing, no sign child is created and the
finalizer copies only the raw semantic File. The unsigned branch never reads
physical children left from an earlier signed selection. A key File is an
expansion capability, not an input of an unsigned productive spawn. Automatic
and manual ECDSA policy both select signing; the unsigned output group remains
independent of either branch.

The [native application/table qualification](../../testing/security.md#native-v1-application-and-signed-table)
covers SDK 6.1 / ESP32 / v1 reflashable publication and edit/return/replay. One-time
provisioning is a separate workflow; other selections need their own evidence.

An independently requested reflashable V1 bootloader can use
`esp_idf_image(signing_keys = [...])` without demanding that application/table branch. Its
[native qualification](../../testing/security.md#independent-native-v1-bootloader)
uses SDK 6.1 / ESP32 / v1 and explicit reserved boot geometry. Its SDK-required
public key is a real configuration/compilation dependency, so rotating that key
can rebuild the affected bootloader unit. This is separate from V2 private-key-only
downstream signing isolation.


Manual reflashable V1 metadata also checks that a derived hardware-key File
already exists. Configure projects only that existence fact from the explicit
V1 binding and SDK-resolved encoding into an empty scratch sentinel, then removes
it before snapshot capture. No derived secret is produced or exposed there.
The artifact importer accepts that exact SDK-resolved derived path only with
the declared V1 signing binding; another path still fails as undeclared. Manual
SDK mode need not emit a `digest-private-key` producer in its metadata snapshot.
The downstream signing action derives its actual key in separate temporary
scratch and never consumes the metadata sentinel.

The selected SDK's `components/partition_table/CMakeLists.txt` conditions its
automatic signing command on `SECURE_BOOT_BUILD_SIGNED_BINARIES` and
`SECURE_SIGNED_APPS_ECDSA_SCHEME`. The explicit downstream security owner preserves
that binding while keeping private keys out of generic producers; disabling the
automatic command does not remove a required deployment signature.

Private-key bytes reach signing and public-key extraction. Verification consumes
the signed bytes and public File independently; Configure receives logical/version
metadata and the required V1 public File. These input edges explain why key-byte
changes need not enter native configuration.

```mermaid
flowchart LR
  I["Original image or explicit data File"] --> S["SDK signing"]
  K["Declared private key"] --> S
  K --> E["Extract public verification File"]
  E --> V["SDK verification"]
  S --> V
  V --> P["Verified BIN and public evidence"]
  M["Logical key/version and V1 public File when required"] --> C["Native Configure"]
```

## Secure Boot V1 One-Time Bootstrap And Updates

The ESP32 native one-time profile uses declared defaults selecting
`SECURE_BOOT_V1_ENABLED` and `SECURE_BOOTLOADER_ONE_TIME_FLASH`. Its bootstrap
bootloader remains the raw native image: do not give that image `signing_keys`
and do not use a reflashable digest envelope. The application and deployment
table retain their required V1 signatures and matching public trust. Every
executable in the package must select the same one-time profile. The raw
bootloader's explicit native public-key binding must match app/table trust;
missing or different embedded-verification-key bindings fail publication. This
requires no bootloader signature and adds no private File to packaging.

Declare `esp_idf_package(purpose = "secure_boot_v1_bootstrap", ...)` with exactly
one raw bootstrap bootloader and at least one signed app. The normal
`purpose = "deployment"` rejects this profile. Subsequent publication uses
`purpose = "secure_boot_v1_update"`; that purpose rejects any bootloader
replacement. An update can select a signed app or explicit data placements.
Both purposes preserve ordinary layout, signature, size, native auxiliary and
trust checks. The manifest adds public workflow selection and hashes of every
flash File. It contains no device identity, device key or private-key digest.

The SDK-owned local operator is `@sdk//tools:provision-v1`. Its build prepares
runfiles; execution is an explicit device operation. Ordinary `tools:flash` and
`tools:encrypted-flash` reject bootstrap packages. An operator who deliberately
wants first-boot provisioning invokes, from their consumer workspace:

```sh
bazel build //:bootstrap_package
bazel run @sdk//tools:provision-v1 -- \
  --package-dir=bazel-bin/bootstrap_package --port=/dev/ttyUSB0 \
  --confirm-one-time-provisioning
```

The bootstrap runtime confirmation is checked before SDK runtime/device access.
Package directory and port are runtime arguments, not Bazel buildsettings. The
command builds no package: it consumes the selected package directory, checks
its declared SDK/release/Python provenance against this SDK operator binding,
validates every flash File hash, then reads the
SDK's ESP32 eFuse fields. Bootstrap requires no enabled secure-boot version,
unused flash-encryption state, a writable secure-boot enable field, a supported
coding scheme and an unused, readable, writable secure-boot key block. When
first-boot encryption is also selected, its key block must likewise be unused.
A read-protected zero is never accepted as an empty block. The checked SDK serial
connection remains open through flashing; the operator does not reopen the port
between checking state and writing. No host command burns an eFuse or derives
this device's bootstrap secret. The selected native bootloader performs its
one-time first-boot provisioning, which changes device security state irreversibly.

Updates select their built update-purpose directory with the same operator's
`--package-dir` and `--port` runtime arguments; no bootstrap confirmation is
needed. Ordinary `tools:flash` also accepts checked update packages through
its existing settings. Both paths require V1 already enabled and V2 disabled.
This preflight establishes the workflow state, not the identity of the installed app verification key. On-device
trust and acceptance remain SDK/device concerns. The command does not offer
bootloader recovery, eFuse reset, external signing or a generic eFuse API.

The separation matters because cached host artifacts can be reused across
devices, while one-time state belongs to one explicit operator invocation:

```mermaid
flowchart TD
  C["Declared native V1 one-time configs and local app/table key"] --> B["Raw bootstrap bootloader + verified app/table"]
  B --> P["Checked bootstrap package and public File hashes"]
  P --> O["Local provision-v1: runtime package path/port; bootstrap confirmation"]
  O --> F["Validate hashes and SDK eFuse preflight"]
  F --> W["Flash using the same checked serial connection"]
  W --> D["Native first boot: device-owned secret, digest and irreversible enable state"]
  U["Checked update package without bootloader replacement"] --> V["Local flash: require already enabled V1"]
  D --> V
```

Port, confirmation, device state and operator runtime stay outside all image,
signing, table and package actions. Building this target prepares only its SDK-local runtime; it does not build
firmware, authorize hardware access or perform it. Host/virtual-SDK checks and hardware qualification are
recorded separately in the [security evidence](../../testing/security.md).

## Flash Encryption

Select the SDK flash-encryption policy in each image configuration's declared
defaults. Packages contain checked plaintext, public encryption selection and
region bounds. No device key enters a build action. An ordinary flash can prepare
the SDK's first-boot encryption flow; device state is an explicit operator concern.

```sh
# Development-mode download encryption on the explicitly selected device.
bazel run @sdk//tools:encrypted-flash \
  --@rules_esp_idf//tools:package=//:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0

# Offline encryption, without hardware access. Output must be a new directory.
bazel run @sdk//tools:encrypt \
  --@rules_esp_idf//tools:package=//:package -- \
  --key /operator/flash.key --output /operator/deployment
```

The offline command uses SDK espsecure with the selected eFuse encoding, checks
ciphertext padding against placement limits and leaves explicitly plain regions
unchanged. Its output manifest identifies ciphertext; it contains no key hash,
key path or device identity. Key-manager provisioning has no offline adapter.

## Independent ESP-TEE

A supporting SDK exports `@sdk//:tee`. Declare the application's config with
`tee_mode = "application"`. Declare the secure image's own config using
`project = "@sdk//:tee"`, `build_system = "v1"`, `tee_mode = "secure"` and an
explicit `tee_partition_table` File. A public filegroup on the app config's
`esp_idf_partition_table` output group supplies that File without compiling the
app. Each config selects its own defaults, explicit `tee_deps` native/catalog
requirements and optional `tee_services` component imports plus
`tee_service_yaml` Files. App and TEE receive the same declared
service interface inputs, with independent native generated snapshots.

The forward table File connects application and secure configuration without an
application-compilation prerequisite. Their compilation branches meet later at
checked placement and packaging; arrows carry File dependencies between the
independent owners.

```mermaid
flowchart TD
  Y["Shared declared YAML/public headers"] --> A["App config with own defaults"]
  Y --> C["TEE config with own defaults and services"]
  A --> T["Native partition table File"]
  T --> C
  A --> AI["Application image pipeline"]
  C --> TI["TEE image pipeline"]
  B["Independent bootloader config/image"] --> P["Typed compatible placements and explicit package"]
  AI --> P
  TI --> P
```

For a local service whose CMake branch exposes only headers to the application,
declare separate `esp_idf_import_component` targets for its application interface
and secure implementation. They use the same `component_name` and CMake entry;
only the secure import needs the implementation source Files. Pass the respective
target in each config's `tee_services`. Keep shared headers/YAML in both declared
inventories. An implementation File explicitly declared in an application's
exported include scope remains a possible textual input of conservative compiler
and linker fallbacks; it cannot safely be discarded by filename extension.
Export a public header directory such as the SDK example's `include/`, keeping
implementation directories outside that interface in both configurations.

Build the secure image with `esp_idf_image`; place it with
`esp_idf_partition(image = ":tee_image", layout = ":app_image", partition = "tee_0")`.
Use the actual CSV partition name: the single-app SDK table names its TEE slot
`tee`; the OTA table uses `tee_0`/`tee_1`. TEE slots require a typed native TEE
policy and the exact table used at Configure.
Select `esp_idf_image(signing_keys = [...])` for Secure Boot/OTA policy, then
request `esp_idf_binary` for a standalone OTA BIN or use an explicit checked partition. Native TEE
initialization data remains a separate demanded producer. See the independent
[tee_basic example](../../../examples/esp-idf/security/tee/tee_basic/README.md).

For SDKs whose TEE main declares managed dependencies, select that SDK manifest
with the public component-manager extension in MODULE and pass the resulting
`@tee_components//:components` in `tee_deps`. The SDK source facade does not
acquire or infer these dependencies during Configure.

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)

### Specific related detail

- [Signing boundaries](../../adr/0018-signed-artifact-boundaries.md)
- [Encryption operator boundary](../../adr/0019-flash-encryption-operator-boundary.md)
- [Independent TEE decision](../../adr/0020-independent-tee-images.md)
- [Security cache scopes](../cache/security.md)
- [Declared and executed security cases](../../testing/security.md)
