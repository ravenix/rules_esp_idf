# ADR 0018: Signed Artifact Boundaries

## Status

Accepted. SDK-backed signing is a downstream artifact transform. Native signature
metadata uses an explicit key binding; no generic command executor gains permission
to sign merely because espsecure is installed.

## Decision

`esp_idf_image(signing_keys = [...])` owns unsigned conversion and downstream
signing, retaining SDK/chip/configuration, ELF/map and layout. Its compact security
plan derives the signature version from exactly one resolved SDK signing scheme.
RAM signing and an ordinary V1 app-signature operation applied to a V1 bootloader
are rejected. `esp_idf_partition(src = ..., signing_keys = [...])` signs a declared
data File, with explicit version from its key binding and optional SDK V2
skip-padding mode. Layout supplies SDK/chip provenance without introducing a
firmware compilation dependency. Both accept declared `esp_idf_signing_key`
targets, and an empty signer list preserves unsigned behavior.

Signing uses the selected snapshot's espsecure library. Conversion and padding
remain SDK-owned; there is no cryptographic implementation in these rules. The
sign action extracts a public verification key and signs the original File. A
separate signature verification action invokes SDK verification, checks original-payload
preservation and publishes the final BIN plus canonical evidence. A failed
verification cannot produce a published File. The evidence binds input/output and
public-key digests, signature version, operation, SDK/release and chip; private
key contents/digests are absent. An already signed typed artifact cannot be
silently signed again. Signature appending needs an explicit SDK/payload/trust
contract. External signing services and HSM integration are deliberately outside
scope, as defined below.

Private key Files enter only signing and explicitly demanded public-key extraction
actions. Public keys/evidence may be consumed
by later validation. Key Files must be declared explicitly; no conventional SDK
key filename, ambient environment, consumer search or automatic key generation
supplies them. Users provision release keys outside version control. Test keys
are generated in isolated temporary workspaces by the SDK.

## Local Key Files And Signing Scope

Signing requires an explicitly declared private key File available to the Bazel
action. External signing will not be implemented: this excludes remote signing
services, HSM/PKCS#11 adapters (including locally attached HSMs), external-signature
requests and importing independently signed outputs as verified typed artifacts.
An HSM is one external-key/signing mechanism, not a synonym for all external
signing. A locally attached non-exportable key does not satisfy the private-key
File contract. No public-only binding, external signer command or signature-import
rule is planned. Ordinary Bazel execution-platform and declared-input transport
rules still apply; a local source File does not force local action execution.

ESP-IDF configurations that disable automatic SDK signing remain usable with the
rules' explicit local-key transforms. The SDK's term "external signing" in that
configuration context does not imply a rules-owned HSM/service/import workflow.
Local-key V2 multi-signature support uses ordered SDK append actions and an
explicit package trust set. Empty package trust retains strict single-executable-
key agreement; explicit trust accepts only verified, SDK/chip-compatible signer
sets. Ordinary signed-data keys remain independent.

## Declaration Interfaces And Action Boundaries

Signing belongs to the artifact that needs it. Integrating an explicit signing
selection into an existing image, data-placement or configuration/package rule
does not require a separate public rule for each cryptographic stage. Such an
interface must retain separately cached conversion, security planning, signing,
verification and checked publication actions. It must not move signing into
Configure, generators, the linker or one combined package action. Rule count and
action count are independent architectural concerns.

Signing is selected on images or raw-data partitions. There are no separate
signed-image/data wrapper rules, individual load files or compatibility aliases.
Examples, fixtures and generated API declarations use the integrated interfaces.
The [public API inventory](../reference/esp-idf-build.md) includes integrated
image/data selection, explicit reuse, native V1 tables, local multi-signatures and
one-time package purposes with their separate operator entry.

Integrated signing must preserve existing unsigned defaults and output paths and
ELF-only demand pruning. Declaring a configuration key is not permission to start
signing every image. Reusable signed data must retain one action owner: a raw-data
partition may supply its verified payload/evidence to another placement, whose
own bounds and layout checks remain independent. That consumer must not demand
the first placement's validation. A binary output-group request must also allow
data-artifact demand without demanding placement or a package. Private helpers
share implementation; equivalent signing declarations on different targets do
not establish action-cache sharing. No API cleanup may replace explicit reuse
with repeated signing.

## Native Key And Producer Binding

`esp_idf_signing_key(sdk, key, version, logical_name)` declares the SDK, signature
version and exact project-relative name used by native Kconfig/CMake. Its sole
default output is a separately derived public verification File. Configs accept
this target as `signing_key`; images and raw-data partitions accept it in
`signing_keys` and reject SDK/key/version inconsistencies. A supplied key must match the resolved image's
algorithm and ECDSA curve choice; signature version 2 alone does not distinguish
RSA from ECDSA.

Configure receives only logical-name/version metadata and, for V1, the public
verification File required by the SDK. It never receives the private key File.
The bootloader's declared key-existence check is projected to an empty scratch
sentinel, never a modified SDK/consumer source. No productive cryptographic call
reads that sentinel. SDK variants that need actual private contents during
Configure remain unsupported rather than broadening its inputs.

The completed snapshot binds recognized sign-data operations to the selected
conversion by exact File identities. SDK signed-only size checks are associated
through that same edge; raw conversion and final signature size remain distinct.
Declared key paths, signature versions, executable protocols, outputs and option
sets are checked. Unknown security operations/options or undeclared keys fail.
The compact conversion recipe retains only elf2image arguments, preserving its
cache boundary when signature policy or key contents change.

V1 native public-key extraction is adapted to copying the pre-derived public File
to the native output identity. Its producer input set contains no private key.
V2 configurations do not demand a public-key extraction action merely by declaring
a key. Image rules own unsigned conversion and their independently verified
selected BIN through separate actions. Secure Boot V1 reflash digests use the dedicated envelope
contract below, distinct from the V1 app-signature operation.

## Native V1 Signed Partition-Table Boundary

SDK 6.1's ESP32 ECDSA signing profile registers a partition-table signing command
when `SECURE_BOOT_BUILD_SIGNED_BINARIES` and
`SECURE_SIGNED_APPS_ECDSA_SCHEME` are enabled. The importer validates its exact
native source/output/version/key edge and projects the unsigned table as semantic
layout. The generic producer performs no cryptography and receives no private
key. Unknown operations, undeclared bindings and unsupported option sets still
fail. A config-owned security plan, sign action and SDK verification action own
the separate deployment File and public evidence.

`EspIdfPartitionTableInfo.binary` and its descriptor remain the unsigned layout;
`deployment_binary` and `security` carry the selected deployment representation.
Neither signed File nor private key enters `EspIdfConfigInfo.files`, compilation
or layout-compatibility inputs. Packages check the deployment proof against the
original layout digest, SDK/chip, final size and public key. V1 table signing is
required by the resolved ECDSA policy even when automatic native signing is
disabled. Missing verification evidence cannot bypass publication. A non-ECDSA
V1 key binding can preserve unsigned table bytes through an explicit unsigned-table
plan; it does not claim a signature.

The [native V1 application/table/package fixture](../testing.md#native-v1-application-and-signed-table)
qualifies SDK 6.1 / ESP32 / CMake v1 reflashable publication, actual SDK verification,
key/source/data edits, unchanged rebuilds and clean replay. Its public-key changes
legitimately reach SDK compilation consumers; the unsigned table/layout is reused.
The [one-time bootstrap/update workflow](../testing.md#native-v1-one-time-bootstrap-and-updates)
has separate native SDK and virtual/mocked operator evidence. Representative
validation follows the actual SDK security scheme and adapter behavior, while
reports retain their exact execution scope. Host signature primitives alone do
not establish native publication or hardware provisioning.

## Execution And Cache Ownership

Security tools have their own SDK Python action capability, with the same worker,
release and complete constrained package snapshot as the generator/compiler. The
security implementation is absent from both ordinary generator and compiler
runtime input closures. It introduces no package resolver, Python default,
compiler distribution or physical SDK extraction. All security actions carry
block-network and use normal Bazel scheduling/caching.

The plan consumes configuration metadata only when scheme selection requires it;
the signing action consumes that compact plan, the original BIN/data and its key.
The private key enters neither Configure nor source/compile/link planning. A
key-only edit therefore cannot recompile, relink or reconvert the image. An
SDK-required embedded public key is a genuine compilation dependency and must
not be filtered out. Unrelated model fields leave plan bytes equal. ELF-only
requests forward the original ELF/map without reaching signing/verification.

Existing unsigned image output paths and per-unit/archive ownership are unchanged.
Signatures have their own output/action owners within the declaring artifact target. SDK algorithms may produce
randomized signatures; their randomness is never replaced with a seeded or fixed
source. Unchanged action-cache reuse and exact disk replay are distinct from
byte-identical independent signing, which is not guaranteed.

## Validation

SDK interoperability tests generate temporary V1/V2 keys, sign real payloads,
verify through espsecure, check original-source binding and inspect public
evidence. Recipe tests preserve bytes under unrelated metadata changes and reject
ambiguous schemes and RAM policies. Full image builds, source/key edits, clean
cache replay, worker execution and hardware boot require separately recorded
evidence in docs/testing.md.

## Checked Signed Publication

Partitions carry the original verified BIN and public signature evidence into
package revalidation. Executable/data kinds, SDK/chip, signature version, public
key hash and final binary hash must agree. SDK signed-app and Secure-Boot-V2
bootloader policies require this evidence; an unsigned conversion cannot bypass
publication by using the native signed filename. Final signed size is checked
against the actual partition. By default, a package rejects different executable signing keys. Explicit
`trusted_signing_keys` supplies a public trust set, with capacity, signature
version and signer-set checks; data keys remain independent.

OTA without hardware secure boot uses the SDK's signed-app policy and the same
integrated image signing selection. The OTA payload is the image's
`esp_idf_binary` output group; DefaultInfo additionally retains ELF/map. Requesting
the BIN does not demand a bootloader, table publication, OTA initialization or
package. A separately requested package includes native initialization data
through existing bounded producers. Unsigned publication requests and manifest
serialization remain unchanged.

## Secure Boot V1 Reflash Envelope

An ESP32 V1 reflashable bootloader uses SDK `digest-private-key` followed by
`digest-secure-bootloader`, never an app-style V1 signature. The derived hardware
key exists only in temporary sign-action scratch and is never published. The
SDK chooses the native coding length; random IV generation stays native.

The check action compares SDK-parsed embedded bootloader semantics with the
original. Evidence explicitly records `operation = bootloader-digest`; it does
not claim that a symmetric digest can be verified using a public key. Package
placement preserves the table's bootloader slot and, only for this exact native
ESP32 reflash policy, extends the checked envelope to the SDK-defined prefix at
flash zero. Appending a V1 app signature to a bootloader is rejected. SDK V1
one-time secure boot does not use this host reflash envelope.

The derived secret stays in sign-action scratch. Only the envelope leaves that
boundary; the check receives the original bootloader separately to compare the
embedded image. Arrows carry Files or scratch data, and the final check does not
claim public verification of the symmetric digest.

```mermaid
flowchart LR
  K["Declared V1 private key"] --> D
  R["Original bootloader image and ROM offsets"] --> B
  subgraph S["Sign action"]
    D["Derive digest key in temporary scratch"] --> B["SDK bootloader digest generation"]
  end
  B --> E["Envelope and embedded image"]
  E --> V["SDK-parsed embedded-image and region check"]
  R --> V
  V --> P["Checked publication; no derived secret output"]
```

The SDK CLI adapter preserves installed-library semantics across esptool 4/5
command and option vocabulary. File operands become absolute within the action,
so dash-prefixed source/key filenames cannot turn into command options. Neither
normalization changes payload bytes, SDK selection or serialized evidence.

## One-Time V1 Operator Boundary

One-time V1 bootstrap and update are explicit package purposes, separate from
ordinary deployment and the reflashable host digest envelope. Bootstrap requires
a raw native bootloader and signed app/table; update forbids bootloader
replacement. Public manifest hashes bind every flash File. An independent
SDK-owned `tools:provision-v1` command consumes a previously built package through
runtime `--package-dir` and `--port`, with bootstrap confirmation. It checks
SDK/release/Python provenance, validates hashes and preflights SDK eFuse state before
flashing through the same serial connection. Its build graph contains no image
or package dependency and no device setting. It burns no eFuses itself: the
selected native first boot owns device-secret generation, ROM digest and enable
state. Ordinary flashing rejects bootstrap intent and checks already-enabled V1
for update intent. No operator/device input enters productive artifact actions.

Builds, SDK interoperability and virtual/read-only preflight checks establish
host contracts; they do not establish device provisioning or hardware boot.

## Public Scope Kept Deliberate

Standalone SDK-as-`cc_library` exports (`idf_as_lib` as a foreign consumer-owned
link pipeline), a legacy GNU Make backend and interactive menuconfig/confserver
will not be implemented. The public image boundary owns SDK-derived configuration,
compilation and linking; configuration comes from declared defaults/Kconfig inputs.
CMake v1/v2 remain explicit metadata interpreters inside BUILD actions, rather
than an alternative productive compiler build. This decision does not reject all
imported CMake projects merely because they use an upstream example's name.
QEMU remains not yet supported and is deferred; it is not deliberately excluded.

## Conditional Native Table Signing

A BUILD-resolved plan emits the selected table route. Its bounded action template
creates a private-key sign child only when the native policy requires it. The
separate finalizer publishes regular deployment/public-evidence Files; unsigned
policy copies only its declared raw source and reads no obsolete physical signed
children. Private key Files are expansion capabilities, not unsigned spawn inputs.
The SDK manual V1 app profile receives its explicitly declared public CMake
resource; an independent bootloader receives the same binding's public File via
its native inherited verification-key variable, without an app build dependency.

Manual reflashable V1 metadata also checks that a derived hardware-key File
already exists. Configure projects only that existence fact from the explicit
V1 binding and SDK-resolved encoding into an empty scratch sentinel, then removes
it before snapshot capture. No derived secret is produced or exposed there.
The downstream signing action derives its actual key in separate temporary
scratch and never consumes the metadata sentinel.
