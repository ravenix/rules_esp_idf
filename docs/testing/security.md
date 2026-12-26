# Security, encryption and TEE evidence

[Documentation](../README.md) · [Topic index](../testing.md)

Commands use the module root unless a consumer workspace is explicitly specified.

`//tests/integration:esp_idf_signed_ota_test` declares a real SDK OTA-only app,
raw independent bootloader, signed data and package, with private key edits,
app source edits, input returns and clean disk replay. No hardware is accessed.
Unit publication cases check required signatures, mixed executable keys, stale
public evidence and final signed-data size. Execution evidence is recorded
separately from this declaration.

`//tests/unit:esp_idf_encryption_test` executed successfully with the selected
SDK esptool 5.7.0 runtime on Linux x86_64. SDK encryption/decryption restored the
original plaintext; explicitly plain regions stayed unchanged, region overflow
published no partial deployment, and mocked esptool calls selected the exact
subset before hardware. Release-mode encrypted download was rejected before
calling esptool. This validates functional SDK interoperability without hardware.
`esp_idf_flash_encryption_test` separately declares real native configuration,
publication and private signing-key/source cache edits; no device key enters it.

SDK crypto unit coverage also executed V2 ECDSA-256 signing/verification and
rejected a mismatched curve. The V1 bootloader case executed native SDK key
derivation/digest generation and checked SDK-parsed embedded image semantics;
it does not claim public verification of a symmetric digest or hardware boot.
Legacy esptool 4 command/option translation is a mocked protocol check, not an
executed older-SDK signing matrix result.

Executed native OTA-only and flash-encryption publication/cache probes on Linux
x86_64 / Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1: both complete tests passed.
The explicit shared disk cache was warm. The OTA-only first run had 443 disk
cache hits and 619 sandboxed processes; the encryption case had 33 hits and
1,030 sandboxed processes, with 74 internal actions each. These are validation
runs with the current compiler/archive implementation, not empty-cache
benchmarks. Each includes signed app and
data, an independent raw bootloader and a checked package. Private-key edits ran
exactly two Sign, two VerifySignature, two Partition and one Package action,
without Configure/compile/archive/link/conversion. A data edit ran only one Sign,
VerifySignature, Partition and Package. An app body edit compiled one unit and
updated only that app and its publication consumers. The OTA-only case reused
its archive from cache; the encryption case executed its one affected archive.
Unchanged builds, all input returns and clean
disk replay ran no productive ESP-IDF processes; replay reported 1,062/1,063 disk
cache hits and restored original public BIN hashes. The SDK directly verified
published signed BINs in every phase. Intermediate verification files are not
required to materialize when a cached package already supplies its outputs.

The encryption fixture explicitly selects NVS key protection through flash
encryption and declares an NVS-key slot; it does not select a device eFuse HMAC
key or generate host-side NVS secrets. The package remains plaintext with checked
per-offset policy. Neither test performs hardware access or establishes remote
cache transport, independent fresh-signature reproducibility, first-boot key
provisioning or acceptance on a device.

The standalone `storage/filesystem_images` example was executed from the generated
release archive on Linux x86_64 / Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1.
Its declared native-publication output produced SPIFFS, raw FATFS and wear-levelled
FATFS binaries without demanding application compilation. The unchanged build
ran only one internal Bazel action and retained all three published BIN hashes.

Independent TEE validation is exposed by
`//tests/integration:esp_idf_tee_test` and `esp_idf_signed_tee_test`. Their declared
SDK 6.1 / ESP32-C5 / v1 cases build separate application, TEE and bootloader
images, change application/service implementations and shared service YAML, restore inputs
and perform clean disk replay. The signed case also rotates the temporary key
and directly verifies each published executable with the selected SDK.

The service fixture declares an application-facing CMake/YAML import separately
from the secure implementation import. Implementation Files shared into an
application include scope remain valid inputs of conservative compiler/linker
fallbacks. The fixture keeps those existing completeness rules and instead
selects each configuration's actual service inventory.
Its public include directory follows the original SDK example and contains no
implementation bodies. Unique body comments and interface names make
mutation inputs fresh in a warm shared cache; baseline and restored bytes stay
identical. Per-stage Bazel profiles are retained in the test outputs for diagnosis.

Large SDK and standalone-example fixtures honor `TEST_TMPDIR`; select a temporary
filesystem with room for their complete File-bound plans using
`--test_tmpdir=/path/to/temporary/storage` and run them with
`--local_test_jobs=1`. This changes test storage/scheduling, not productive input
bindings or cache policy. Private test keys remain confined to temporary consumers.

The optional real GCC launch test was executed with an explicitly selected
`/usr/bin/gcc`. Both JSON and response protocols resolved an SDK header macro
outside all include directories and produced identical object bytes. A scalar
macro naming that same file retained its original value. Unit cases also verify
exact transitive File bindings, definition/undefinition ordering and isolation
between search contexts. This host compiler check is separate from the SDK matrix.

The optional real GCC/archiver test also executed native member aliases, including
two distinct objects with the same native basename. JSON and response archive
outputs were identical. A GNU linker script using `*libmain.a:unit.c*` selected
their code into its requested section, confirming the foreign member identity
contract independently of the SDK examples. Module object paths stayed unchanged.

SDK-free validation passed all 72 unit/analysis/documentation targets in the
module and again from a freshly extracted release archive. API generation and
the release archive contract also passed in the module. The publication test additionally
executed rejection of evidence with a mismatched SDK signing scheme or curve.
The final compiler/archive implementation passed the repository action-template
and network-policy tests with nested Bazel 9.0.2 and 9.3.1. The network probe
forces execution of 16 pipeline/security mnemonics and checks individually reachable
positive controls; these checks do not infer isolation from transport-cache hits.

The standalone `security/tee/tee_basic` example passed from the generated archive
on Linux x86_64 / Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1. Its first build
executed 1,104 sandboxed processes, with one disk-cache hit and 71 internal actions;
this is an implementation-validation run, not an empty-cache benchmark. App,
TEE, bootloader and partition table were published and checked. Its unchanged
build ran only one internal action, no productive ESP-IDF processes, and retained
all four public BIN hashes.

The standalone `security/signed_artifacts` and `security/tee/tee_secure_ota`
examples passed from the generated archive using integrated image/data signing
on Linux x86_64 / Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1. The selected SDK
directly verified app/bootloader/data and app/TEE/bootloader signatures respectively.

| Archive consumer | First build | Unchanged build |
|---|---|---|
| `signed_artifacts` | 1,068 sandboxed processes, 77 internal actions | One internal action, no productive ESP-IDF processes; all five public BIN hashes retained |
| `tee_secure_ota` | Two disk-cache hits, 1,455 sandboxed processes, 92 internal actions | One internal action, no productive ESP-IDF processes; all six public BIN hashes retained |

These are shared-cache implementation-validation runs, not empty-cache benchmarks.
Published bytes include native app-OTA and TEE-OTA initialization data as applicable.
Typed TEE placement and the native reference-slot size bound were checked. No
operator, OTA deployment, physical device or hardware acceptance is established.

Run the selected native feature fixtures with
`bazel test //tests/integration:esp_idf_feature_tests --local_test_jobs=1`, choosing
adequate temporary storage as above. The four filesystem/signing/TEE standalone
publication examples are also included in `//tests/integration:esp_idf_examples_test`.
These are separate from physical-device boot, flash/eFuse provisioning and OTA
deployment. The recorded native results identify their actual SDK/chip/backend;
representative adapter checks do not define a chip support whitelist. Remote
execution and on-device TEE acceptance remain separate validation boundaries.

Both independent TEE fixtures completed successfully on Linux x86_64 / Bazel
9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1. The raw first build used 901 disk-cache
hits, 224 sandboxed processes and 82 internal actions; the signed first build
used 1,088 hits, 54 sandboxed processes and 102 internal actions. These reused
shared caches. Each implementation-body edit compiled exactly its one service
or application unit, preserved the other two executable hashes, and reached only
the owning image/publication consumers. Its native import repeated one Configure
and SDK source index, preserving the existing conservative declaration boundary.
Private-key rotation in the signed case ran exactly three Sign, three
VerifySignature, three Partition and one Package action, without
Configure/compile/archive/link/conversion.

The shared interface edit changed its SDK custom-service ID and function name,
matching implementation and public header in both configurations. Under existing
conservative native include bindings it executed 816/raw and 821/signed compiler
actions. Only two archives, two links and one conversion executed in each case;
the signed case signed/verified only the changed TEE image. The bootloader hash
stayed unchanged. Interface edits follow these broader conservative scopes; the
one-unit budget applies to implementation bodies. All unchanged builds and input
returns executed no productive processes and restored baseline hashes. Clean
replay likewise ran no productive processes, with 1,125/raw and 1,142/signed
disk-cache hits. The SDK directly verified all three signed executables after
every signed-case phase.

## Native V2 Signed-Image Regression

`//tests/integration:esp_idf_native_signing_test` completed on Linux x86_64 /
Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1 with an explicitly supplied action
cache and verified download reuse. It requested independent verified application
and bootloader BINs, not a package or a device operation. The first request
executed 918 compiler, 106 archive, two Configure/link/conversion and two
Sign/VerifySignature actions each. These are fixture observations, not a cold-cache
benchmark or universal build budget.

Private-key rotation executed exactly two Sign and two VerifySignature processes,
without Configure, public-key extraction, compile, archive, link or conversion.
An application body edit compiled one unit, updated its archive/link/conversion
and signed/verified only that application. Unchanged builds, key/source return
and clean disk replay executed no productive ESP-IDF processes and recovered both
original BIN hashes. Replay reported 1,051 disk-cache hits. This keeps the V2
private-key boundary distinct from V1's genuine embedded-public-key dependency.

<a id="native-v1-profile-rejection"></a>

## Native V1 Application And Signed Table

`//tests/integration:esp_idf_secure_boot_v1_test` passed on Linux x86_64 / Bazel
9.3.1 / SDK 6.1 / ESP32 / CMake v1. The fixture selects an explicit temporary V1
key, reflashable Secure Boot and a custom 4 MiB layout with the table at 64 KiB.
It builds and publishes the signed application, reflashable bootloader envelope,
V1 data payload and ECDSA-signed table. The SDK independently verifies published
app/data/table signatures and parses the envelope's embedded bootloader. The
symmetric envelope is not claimed to have a publicly verifiable signature.

The first phase used a shared action cache already populated by the V2 case; it
executed 831 compilers, 99 archives, two Configure/link/conversion chains, one
public-key extraction, four SecurityPlan/Sign/VerifySignature actions, one native
table publication, three placements and one package. This is an observed native
profile, not a universal cold budget or hardware result.

Key rotation executed four Sign/VerifySignature pairs, one public-key extraction,
two Configure actions, two generated-source actions, three compilers, two archives,
two links, one LinkOutputs/conversion chain, three placements and one package.
The SDK-required public File is a genuine compilation dependency. No private File
entered Configure/compile, and no unsigned table/layout publication reran.

An application-body edit executed one compiler/archive/link/conversion and one
Sign/VerifySignature/placement/package chain, without Configure or security-plan
execution. A data edit executed exactly one Sign, VerifySignature, placement and
package, with no firmware work. Unchanged, all input returns and clean replay
executed no productive ESP-IDF actions and restored the original published
hashes. Clean replay reported 980 disk-cache hits. The unit contract also checks
that disabling automatic SDK signing does not remove required table signing.
One-time qualification is separate below. Full OTA-only ECDSA application/package
execution has no matching result here. SDK-compatible chips share the same
implementation contract; these measurements do not impose per-chip testing. No
hardware acceptance is claimed.

## Native V1 Table Policy Profiles

`//tests/integration:esp_idf_v1_ota_table_test` passed on Linux x86_64 / Bazel
9.3.1 / SDK 6.1 / ESP32 / CMake v1. It requests resolved configuration and both
unsigned/deployment table output groups, without compiling firmware. Automatic
and manual OTA-only ECDSA modes produce SDK-verified signed deployment tables
with the same unsigned layout hash. The automatic phase executed one Configure,
public extraction, GeneratorPlan, GenerateSources, PartitionTable, SecurityPlan,
Sign and VerifySignature action each. Switching to manual mode executed
Configure/generator/table/security-plan work, reused the signed result from the
shared cache and still passed direct SDK verification. Its independent manual
bootloader configuration executed one Configure, with no firmware or signing
action. This is table/configuration qualification, not a full OTA-only ECDSA
application/package or device result.

Switching to unsigned policy kept the unsigned layout hash, published the raw
bytes as deployment bytes, and executed no Sign action. Changing the retained
V1 key binding in that unsigned mode executed only one public extraction and
Configure: neither signing nor signature-evidence finalization reran. The real
configuration's public resource remains a declared input; it is not pruned to
obtain this budget. Unchanged builds and key return executed zero productive
actions. The probe also exercises a signed-to-unsigned template transition:
unsigned publication uses its declared raw source, without inspecting obsolete
physical children of an expansion that now contains no signing action.

`//tests/integration:esp_idf_v1_secure_boot_table_test` also passed its focused
`--test_arg=--table-mode=manual` case on that matrix with reflashable Secure Boot
V1 enabled. Its table phase executed one Configure, public extraction,
GeneratorPlan, GenerateSources, PartitionTable, Sign and VerifySignature each;
the SecurityPlan recipe was reused from the shared cache. The SDK directly
verified the signed table. The independent manual bootloader configuration
executed only Configure. It receives the declared public verification File and
projects the exact SDK-resolved derived-key existence check into empty metadata
scratch, without deriving a hardware secret there. The unsigned layout stayed
identical and the unchanged phase executed zero productive actions. Unit cases
reject another manual verification resource or derived path, a missing local
binding, V2 substitution and an out-of-build path. This focused result qualifies
manual native metadata/table publication; the independent signed bootloader
binary and complete application/package have their separate evidence below and
above respectively.

## Independent Native V1 Bootloader

`//tests/integration:esp_idf_secure_boot_v1_bootloader_test` completed on Linux
x86_64 / Bazel 9.3.1 / SDK 6.1 / ESP32 / CMake v1 with an initially empty private
action cache and verified download reuse. It requests only the signed independent
bootloader; neither application configuration nor partition-table generation is
demanded. Its explicit 64 KiB table-offset policy reserves the native boot region.
The SDK parses the embedded firmware in the published digest envelope, and the
public evidence identifies `operation = "bootloader-digest"`. There is no claim
of public signature verification for this symmetric envelope or of device boot.

The first build executed 113 compiler, 26 archive, one Configure and one
link/conversion action, plus one public-key extraction, Sign and VerifySignature
action each. Key rotation executed one public-key extraction and Configure, then
one compiler/archive/link/conversion chain and one Sign/VerifySignature pair.
The SDK-required public verification File changes legitimately: its one affected
bootloader unit must be rebuilt. No private-key File enters Configure or compiler
inputs. This differs from V2's exact key-only downstream signing budget and must
not be described as universal key-edit compilation isolation.

Unchanged, key return and clean replay executed no productive ESP-IDF processes
and restored the original public BIN hash. Return reported 11 disk-cache hits;
clean replay reported 154. These are fixture observations, not cross-worker or
fresh-signature reproducibility claims. This independent bootloader result is
narrower than the separately qualified application/table/package case above.

## Native V2 Multi-Key Packages

`//tests/integration:esp_idf_multikey_signing_test` passed on Linux x86_64 /
Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / CMake v1 with two ordered local executable
signers, one data signer and an explicit package trust set. The fixture reserves
64 KiB before the table for its fully signed bootloader; production size guards
remain active. The SDK independently verifies each executable signer and the
data signature. Unit cases reject duplicate/missing signers, incompatible trust
and a signer count exceeding the selected chip capacity.

In the warm shared cache, the first phase executed 918 compilers, four archives,
two Configure/link/conversion chains, five Sign, three VerifySignature and one
package action. Primary-key rotation executed five Sign, three VerifySignature,
one public extraction, three placements and one package. Rotating only the
second executable key executed two Sign, two VerifySignature, one public
extraction, two placements and one package; the first signed prefixes were
reused. Neither key edit executed Configure, compile, archive, link or conversion.
An application body edit compiled one unit, reused its archive, updated its
link/conversion, appended two signatures and verified only that application.
A data edit executed one Sign/VerifySignature/placement/package chain. Unchanged,
all input returns and clean replay executed no productive ESP-IDF actions and
restored baseline hashes. Replay reported 1,072 disk-cache hits. These are native
host checks, not hardware trust provisioning or remote-worker qualification.

## Shared Unsigned Image And Data Owners

The repeated native V2 multi-key qualification also requested a signing variant
through `esp_idf_image(base = ":signed_app", ...)` after selecting that original
owner's unsigned outputs. The fixture first clears that target's `signing_keys`;
its label is retained, but `base` never accepts an already signed image.
The variant's ELF demand executed zero productive
ESP-IDF actions. Its BIN/evidence demand executed exactly one SecurityPlan, two
Sign and one VerifySignature action, with no Configure, compile, archive, link or
conversion. The SDK independently verified both variant signatures. Baseline
compilation was already cached in this repeat run; its source mutation includes
a fresh fixture comment so that the one-unit compile budget is exercised even
in a warm shared cache. Input returns and replay remained empty, with 1,072 replay
disk-cache hits.

`//tests/integration:esp_idf_security_artifacts_test` passed on Linux x86_64 /
Bazel 9.3.1 / SDK 6.1 / ESP32-C5 / v1 with two raw-data BIN demands, where the
second partition reused the first owner's typed payload. The first request
executed one SecurityPlan, one Sign and one VerifySignature. Private-key and
payload edits each executed exactly one Sign/VerifySignature pair. Unchanged,
input returns and replay executed no productive actions. No Configure, firmware,
placement or package action was demanded in any phase. This qualifies data-owner
reuse and BIN-only pruning; it does not claim that unrequested placement checks
were executed.

## Native V1 One-Time Bootstrap And Updates

`//tests/integration:esp_idf_secure_boot_v1_one_time_test` passed on Linux x86_64 /
Bazel 9.3.1 / SDK 6.1 / ESP32 / CMake v1 with the SDK's one-time profile, an
explicit temporary local key and a 4 MiB layout whose table starts at 64 KiB.
It publishes a raw native bootloader, verified V1 app/data/table and explicit
bootstrap intent. The SDK parses the raw bootloader and independently verifies
all published signatures in each phase; no host reflash envelope is substituted.

The shared-cache first phase reused baseline compilation except three genuine
public-key-consuming units and two archives. It executed two Configure/link/
conversion chains and three SecurityPlan/Sign/VerifySignature chains. Key rotation
executed one public extraction, two Configure, three compilers, two archives,
two links, one conversion, three Sign/VerifySignature/placement chains and one
package. These are the SDK's embedded-public-key dependencies, not private Files
entering configuration or compilation. A fresh application-body edit compiled
one unit, reused its archive and updated only its link/conversion/signature and
publication consumers. A data edit executed one Sign/VerifySignature/placement/
package chain. Unchanged, all input returns and clean replay executed zero
productive actions; replay reported 977 disk-cache hits and restored hashes.

A focused `--test_arg=--first-only` run also passed with the bootstrap raw
bootloader's explicit public-key binding checked against app/table trust. After
bootstrap it built an update-purpose package without a bootloader replacement:
exactly one Package action executed, with no firmware, signature or placement
action. The SDK verified the update app/table. First and unchanged builds of
`@sdk//tools:provision-v1` both executed zero productive artifact actions. The
operator has no image/package dependency; package directory and port are runtime
arguments. No operator was run against a device.

Publication units reject missing/different raw-bootloader public bindings,
bootstrap without a bootloader/app, update with a bootloader and missing SDK
Python provenance. Operator units check bootstrap confirmation before runtime/
device access, SDK/provenance mismatch, relative workspace paths, two runtime
ports, update selection, tampered Files and failed preflight without writes.
Successful mocked flashing receives the same loader object checked by preflight.
The selected SDK's virtual ESP32 eFuse model accepts fresh bootstrap and rejects
update on that fresh state; enabled/protected/occupied-field cases are modeled
without burning eFuses. These checks do not qualify physical first boot, ROM
acceptance, device-secret provisioning, serial writes or on-device OTA behavior.

## Related contracts

- [Architecture decisions](../adr/README.md)
- [Build reference](../reference/esp-idf-build.md)
- [Cache boundaries](../reference/esp-idf-cache-audit.md)
- [Validation and limitations](../testing.md)
