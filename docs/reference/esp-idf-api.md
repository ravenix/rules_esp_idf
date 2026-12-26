# Public API Inventory

<a id="target-public-api"></a>

[Documentation](../README.md) · [Current build API](esp-idf-build.md) · [Signing decision](../adr/0018-signed-artifact-boundaries.md)

This inventories the implemented public interfaces: eleven BUILD declarations,
four MODULE extensions and fourteen provider types. Signing is selected on
existing image/data owners, including ordered local V2 signers, explicit package
trust and native V1 table/bootstrap/update publication. Separate signed-image/data
wrapper rules and their load files are absent. External signing is deliberately
excluded. See the [feature status overview](esp-idf-support.md) for the exact
qualified SDK/chip/backend combinations and hardware limits; implementation and
native/device qualification remain separate claims.

QEMU is **not yet supported**.
It is not a deliberately excluded feature. No QEMU rule, MODULE tag, runtime
repository or operator command is part of this API. See the
[current simulator status](esp-idf-qemu-notes.md).

The API also exposes one mechanical source repository rule, the toolset helper
and Kconfig constructors. Module version remains `0.0.0`; SDK configuration
continues to use the explicitly selected CMake v1/v2 interpreter within BUILD.

## BUILD Declarations

Load the eleven declarations from `@rules_esp_idf//esp_idf:defs.bzl` or their
corresponding individual `esp_idf_<name>.bzl` files. Standard Bazel attributes
such as `name`, `visibility`, `tags`, `testonly` and compatibility constraints
retain their usual meanings; the tables list module-specific attributes.

### Components And Project Inputs

These seven declarations retain their existing responsibilities and attributes.
Their complete current behavior is in the [component](build/components.md),
[configuration](build/configuration.md) and [resource](build/resources.md) references.

| Declaration | Module-specific attributes | Responsibility |
|---|---|---|
| `esp_idf_component` | `srcs`, `hdrs`, `deps`, `local_deps`, `includes`, `local_includes`, `defines`, `local_defines`, `copts`, `cxx_standard`, `component_name`, `kconfigs`, `project_kconfigs`, `kconfig_inputs`, `linker_fragments`, `alwayslink` | Native declaration with explicit exported/local interfaces; no standalone compilation. |
| `esp_idf_dependency_group` | `deps`, `kconfig_conditions` | Action-free grouping with SDK-resolved Kconfig conditions. |
| `esp_idf_embed` | `src`, `mode`, `logical_name` | One explicit BINARY/TEXT resource and native symbol identity. |
| `esp_idf_import_component` | `cmake_lists`, `srcs`, `component_name`, `identity`, `sdk_identity`, `catalog`, `all_components`, `components` | Explicit CMake source import or typed SDK/catalog component selection. |
| `esp_idf_project` | `project_name`, `project_version`, `project_scope`, `deps`, `imports`, `cmake_inputs`, `kconfigs`, `project_kconfigs`, `kconfig_inputs` | Native project metadata and complete declared topology/resources. |
| `esp_idf_import_project` | `cmake_lists`, `srcs`, `cmake_target`, `project_scope`, `deps`, `imports`, `cmake_inputs`, `kconfigs`, `project_kconfigs`, `kconfig_inputs` | Original CMake project entry and complete declared source inventory. |
| `esp_idf_signing_key` | `sdk`, `key`, `version`, `logical_name` | Explicit local private key binding; version 1/2 and native project-relative key identity. Only its derived public key is a default output. |

### Configuration And Artifacts

An empty signer list preserves unsigned image/data behavior. Signing remains
separate downstream work within the selected artifact owner; package purposes
select publication intent, not an operator action.

| Declaration | Core selection | Signing and publication |
|---|---|---|
| `esp_idf_config` | `sdk`, `project`, `build_system`, `defaults`, `signing_key`, `file_timestamp`, `tee_mode`, `tee_partition_table`, `tee_service_yaml`, `tee_deps`, `tee_services` | Its `signing_key` is native metadata, not blanket image signing permission. Its existing key binding supplies a required native table signature through separate downstream actions. Unsigned semantic layout remains independent. |
| `esp_idf_image` | `config`, `chip` | `base` for signing variants of an existing unsigned image (exactly one of `config`/`base`), and `signing_keys = []`: ordered key-binding targets selecting local signing. ELF/map are unchanged; the selected BIN is verified when signing is requested. |
| `esp_idf_partition` | `image`, `src`, `layout`, `partition` | `signing_keys = []` and `skip_padding = False` for raw data. typed raw-data partition reuse through `src`; every placement keeps its own validation. |
| `esp_idf_package` | `partitions`, `output_dir` | `trusted_signing_keys = []` for an explicit executable/table trust set, and `purpose = "deployment"` for ordinary or V1 bootstrap/update publication. Packages consume verified artifacts; they do not bulk-sign images. |

`signing_keys` accepts `esp_idf_signing_key` targets, not bare private-key Files,
command strings, public-only bindings or externally signed outputs. A single-key
workflow uses a one-element list. Signature version is supplied by the binding
and checked against the selected image's SDK scheme; it is not guessed from a
filename. Data uses the binding's explicit version. SDK identity/release,
algorithm and curve must agree with the selected context. Every declared signer
must be verified; missing, duplicate or incompatible signers fail.

The image's primary signer must match a native `config.signing_key` when that
binding is present. Additional V2 signers belong to downstream security actions;
their private Files do not enter configuration. Ordered signing selection keeps
SDK slot/order semantics. SDK/chip capacities are authoritative: a generic
three-key limit is invalid, and a V1 configuration with one embedded verification
key does not acquire multiple trust roots through this API. SDK signature
appending operates on owned intermediate Files to reach the declared signer set;
there is no separate append rule or in-place mutation of an input.

`trusted_signing_keys` declares intended executable/table trust, not device eFuse
state. An empty list retains the existing strict single-executable-key policy.
An explicit set allows only SDK/chip-compatible combinations with verified signer
evidence and the required bootloader/application/table trust relationship. It
does not authorize arbitrary different executable keys merely because they occur
in one package. Independent ordinary data keys remain independent. The signer
list on an artifact defines its required signatures; package trust selects
acceptable roots, without claiming their provisioning or revocation on hardware.
Package trust checks consume only separately derived public keys and evidence;
the private Files in those bindings do not become package-action inputs.

The package purposes are `deployment`, `secure_boot_v1_bootstrap` and
`secure_boot_v1_update`. A V1 bootstrap package contains the SDK's one-time
bootloader/app/table profile; it does not pretend the raw one-time bootloader is
a host-signed reflash envelope. Ordinary flashing must reject that purpose and
require the dedicated local provisioning command. An update package must satisfy
the native update policy and must not silently request initial provisioning.
Reflashable V1 envelopes keep their SDK digest operation and scratch-only derived
secret. These purposes are independent of external/HSM signing, which is excluded.

### Signing Selection And Data Reuse

Integrated signing is explicit on an image or raw-data partition. Merely declaring
a configuration key does not sign all images. `image` and `src` remain mutually
exclusive; image signing belongs to `esp_idf_image`, and setting signing options
again on an image placement fails. Data `skip_padding` is valid only for the SDK
V2 data mode. Typed already-signed data may be reused, but may not be signed again.

In this example, both placements use one sign/verification owner. The keys are
explicit `esp_idf_signing_key` targets and both slots belong to the selected table:

```starlark
esp_idf_image(
    name = "app",
    config = ":app_config",
    chip = "esp32c5",
    signing_keys = [":release_key"],
)
esp_idf_partition(
    name = "storage_primary",
    src = "storage.bin",
    layout = ":app",
    partition = "storage_a",
    signing_keys = [":data_key"],
)
esp_idf_partition(
    name = "storage_backup",
    src = ":storage_primary",
    layout = ":app",
    partition = "storage_b",
)
```

`src = ":storage_primary"` selects the typed data BIN and public security evidence,
not its DefaultInfo validation File. It does not reuse that placement's bounds
or require its validation action. The receiving target supplies an explicit
layout and checks its own SDK/chip, partition kind, region, final size and public
evidence. Typed executable partitions are not accepted as raw data. A direct
partition build still requests validation; an `esp_idf_binary` output-group request
selects only the data artifact, without compiling the layout image or demanding
placement/package actions. This retains standalone signed-data demand without
another public signing rule. Choosing two independent signing owners remains
explicitly different from reusing one owner's verified payload.

Why does a second placement avoid a second signature without inheriting the
first placement's checks? Solid arrows below carry declared Files/evidence. The
security node represents separate sign and verification actions; the two placement
checks share their outputs, not each other's validation:

```mermaid
flowchart LR
  S["Declared data File"] --> A["Owner A: separate SDK sign and verification actions"]
  K["Declared local key File"] --> A
  A --> B["One verified data BIN and public evidence"]
  B --> P["Owner A: check placement in storage_a"]
  B --> Q["Owner B: check placement in storage_b"]
  L["Unsigned layout and required compatibility evidence"] --> P
  L --> Q
  P --> X["Package selecting storage_a"]
  Q --> Y["Package selecting storage_b"]
```

<a id="optional-qemu-test"></a>

<a id="deferred-qemu"></a>

### QEMU Status

QEMU tests and manual simulation are not supported. There is no public simulator
interface, emulator runtime or executed simulator qualification. The
[simulator status](esp-idf-qemu-notes.md) records the current boundary.

## MODULE Extensions And Source Views

The four extensions below own source/tool acquisition. QEMU selection and emulator
acquisition are absent from ordinary SDK/toolsets.

| Load file and extension | Tag and complete module-specific attributes |
|---|---|
| `//esp_idf:extensions.bzl`, `esp_idf` | `sdk(name, version, source, constraints, execution_hosts, package_index, python_version, python_interpreter)` |
| `//esp_idf:component_manager.bzl`, `esp_idf_component_manager` | `from_manifest(name, manifest, sdk, provided_dependencies, download_dependencies, dependency_environment, refresh)` |
| `//esp_idf:tools.bzl`, `esp_idf_tools` | `toolset(name, sdk, chip, host, versions)` |
| `//esp_idf:python_tools.bzl`, `esp_idf_python_tools` | `configure(index_url, host, interpreter, python_version)` |

All load files are under `@rules_esp_idf`. SDK selection remains an exact reviewed
release or explicit paired source/constraints anchors. An SDK name is not an
ambient default. Component acquisition remains MODULE-owned; manifest parameters
are non-secret and Configure never downloads missing sources.

Two non-extension helpers remain public:

- `//esp_idf:repositories.bzl`: `esp_idf_source_repository(name, root, subdir)`
  creates a mechanical view of explicitly anchored existing sources.
- `//esp_idf:tools.bzl`: `esp_idf_declare_toolset(ctx, name, sdk, chip, host, versions)`
  declares an SDK-bound selection request for advanced consumers. Its existing
  defaults and ownership remain unchanged.

`esp_idf_kconfig` remains available from `defs.bzl` and `kconfig.bzl`, exposing
`equals(symbol, value)`, `all_of(conditions)`, `any_of(conditions)` and
`not_(condition)`. These construct opaque typed execution-time conditions; they
are not Bazel `select` expressions or interactive configuration APIs.

## Public Repository Labels And Operator Commands

Apparent repository names are chosen with `use_repo`. Canonical generated
repository names and private descriptors are not public interfaces.

| Repository | Supported labels |
|---|---|
| `@<sdk>` | `//:sdk`, `//:constraints`, `//:components`, `//components:<name>`, `//:bootloader`, and SDK-dependent `//:tee` |
| `@<sdk>//testing` | Optional `:unity` host library without main and `:unity_main` runner; both testonly. See [host tests](build/host-tests.md). |
| `@<sdk>_sources` | `//:sources`, `//:Kconfig`, and explicitly inventoried original File labels `//:<relative-path>` |
| `@<catalog>` | `//:components`, `//:catalog`, `//components:<identity>` |
| `@<toolset>` | `//:request` |

| Operator target | Contract |
|---|---|
| `@<sdk>//tools:flash` | Existing explicit-device flash of a checked ordinary package. |
| `@<sdk>//tools:encrypted-flash` | Existing SDK-bound encrypted download adapter. |
| `@<sdk>//tools:encrypt` | Existing offline encryption with explicit local key and deployment directory arguments. |
| `@<sdk>//tools:provision-v1` | Local one-time V1 bootstrap/update entry. Runtime `--package-dir` and `--port`; bootstrap requires `--confirm-one-time-provisioning`. Checks SDK provenance, File hashes and native device state. No package/image build dependency. |

Consumers declare no flash, encryption or provisioning BUILD rule.
The existing `@rules_esp_idf//tools:package` label flag selects a checked package
for flash/encryption; `//tools:port` selects its serial device. The V1 operator
uses runtime arguments for a previously built package and port, avoiding any
operator buildsettings or artifact dependencies.
Source/private keys and SDK selection do not become device identity settings.
Building an operator target prepares its declared dependencies; the V1 entry
prepares only its runtime. Running hardware commands
continues to require explicit task authorization.

`@rules_esp_idf//:chip` remains the explicit chip setting for direct configuration
requests; ordinary image consumers select `chip` on their image. Public execution
constraints remain `//esp_idf/constraints:esp_chip`, `:esp_toolset`, `:host_arm_abi`
with `:linux-armel`/`:linux-armhf`, `:host_libc` with `:glibc_2_28`/`:musl`, and
`:macos_runtime` with `:macos_11`/`:macos_older`. Availability of a constraint is
not qualification of that ABI. SDK execution toolchains remain automatically
registered. The execution type `//esp_idf/toolchains:execution_type` and local
operator platforms `:operator`, `:operator_linux_armel`, `:operator_linux_armhf`
keep their existing roles; exported implementation helpers and internal machine,
context, request and runtime settings are not new consumer configuration APIs.

## Providers And Artifact Selection

The fourteen types below are exported from `//esp_idf:providers.bzl`. Providers
carry analysis-time declarations and File handles, never callable build stages.
Security evidence uses explicit schemas and contains only public verification
metadata. Private Files remain on the explicit signing-key binding.

| Provider | Contract |
|---|---|
| `EspIdfSdkSourceInfo` | SDK source Files and exact identity/release, independent of execution tools. |
| `EspIdfToolsetInfo` | Selected SDK tool Files and complete host/machine contract. |
| `EspIdfImportInfo` | Explicit source import and original CMake identity. |
| `EspIdfDeclarationInfo` | Component/resource graph and complete declaration inputs. |
| `EspIdfProjectInfo` | Action-free native/imported project metadata and inputs. |
| `EspIdfComponentCatalogInfo` | Manifest roots, source candidates and SDK/runtime provenance. |
| `EspIdfConfigInfo` | Configuration model/support and native publication handles; no signed table or private key added to its compiler input closure. |
| `EspIdfCompilationInfo` | Compile plan, generated/object/archive trees and index. |
| `EspIdfImageInfo` | Selected final BIN and original ELF/map/size policy. |
| `EspIdfSigningKeyInfo` | Explicit local private File binding and separately derived public verification File. |
| `EspIdfSecurityInfo` | SDK-checked selected BIN and public evidence, including explicit unsigned-table selection. Ordered `public_keys` records multiple signers; `public_key` is the primary key. No private handles in published evidence. |
| `EspIdfPartitionTableInfo` | `binary` is unsigned semantic layout; `deployment_binary` and `security` select separately checked deployment bytes when required. |
| `EspIdfPartitionInfo` | Original/verified payload, selected placement and independent proof; raw-data sources can forward payload/security without demanding that proof. |
| `EspIdfPackageInfo` | Checked package Files/manifest, public `purpose` and SDK/Python provenance; no operator capability. |

No public trust-policy or externally signed artifact provider is required.

| Output selection | Behavior |
|---|---|
| Image DefaultInfo | ELF/map and the selected unsigned or verified signed BIN. No raw unsigned BIN is added when a signed BIN was selected. |
| Config DefaultInfo | Existing model/support only, without signed-table demand. |
| Partition DefaultInfo | Existing placement validation; a direct build executes the check. |
| Package DefaultInfo/runfiles | Checked BIN/ELF/map aliases, deployment `partition_table.bin`, native auxiliaries and manifest. |
| `esp_idf_compile_plan`, `esp_idf_objects`, `esp_idf_archives` | Existing image planning/object/archive selections. |
| `esp_idf_elf` | Original ELF/map, ending before signing and package publication. |
| `esp_idf_binary` | Image's selected BIN; on raw-data partitions, the reusable selected data BIN without placement demand. |
| `esp_idf_partition_table` | Existing unsigned native table on config/image; no image compilation. |
| `esp_idf_deployment_partition_table` | Config/image selected deployment table, signed and verified only when required by native policy. |
| `esp_idf_layout_evidence` | Existing unsigned semantic descriptor or placement compatibility proof. |
| `esp_idf_native_publication` | Existing config-owned native publication tree. |
| `esp_idf_signature_evidence` | Public evidence/keys for the selected image, data payload or config-owned table transform. A table can record an explicit unsigned decision; empty when no transform is selected. |

## Scope And Qualification

Image and raw-data partition owners expose signing through their declared
attributes. Separate signed-artifact wrapper rules or aliases, public signature-
append/table/import/trust-policy rules, `esp_idf_flash_image` and HSM commands
are outside the API. Private security helpers/actions implement the owned transforms.

Whole-SDK-as-`cc_library`/`idf_as_lib` export, a GNU Make backend and interactive
menuconfig/confserver will not be implemented. Declared defaults and the
noninteractive native Kconfig resolver remain the configuration interface; CMake
is retained as the selected configuration interpreter within Bazel actions.

Qualification covers declared local V1/V2 image/data operations, native V1
app/table/package publication, one-time versus reflashable bootloader semantics,
multi-key capacity/trust failures, source/key edits, unchanged rebuilds and
clean-cache replay. Explicit data-owner reuse must execute one sign/verify chain
across different placements/packages; a consumer's binary demand must not request
the first placement's validation. ELF-only and semantic-layout requests must
prune signing, and V2 private-key-only changes must not invalidate Configure,
compile, archive, link or raw conversion. Preserve genuine V1 public-key inputs.

Tests belong under `tests/`, use isolated consumers and do not write hardware.
QEMU is not yet supported; there is no simulator/runtime harness or emulator
qualification. The [executed security cases](../testing/security.md) distinguish
host/native validation from device provisioning and hardware acceptance.
