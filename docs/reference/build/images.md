# Images and typed publication

[Documentation](../../README.md) · [Topic index](../esp-idf-build.md)

Commands use the module root unless a consumer workspace is explicitly specified.

### Images, Partition Tables And Checked Publication

`esp_idf_image(config=..., chip=...)` owns generation, planning, independent
compiler/archive templates, linking and BIN conversion. Project declarations own
all native, imported, ordinary and resource roots. DefaultInfo contains ELF/MAP/BIN
under `<image-target>/<image-basename>.*`. Project names and versions remain native
metadata rather than analysis-time output naming inputs. `esp_idf_elf` stops at
linking; `esp_idf_binary` requests conversion.

Optional `signing_keys` selects explicit `esp_idf_signing_key` bindings on the
image itself. Raw conversion retains its existing path and cache boundary;
separate security planning/signing/verification actions publish the selected BIN
under `<image-target>/signed/<image-basename>.bin`. DefaultInfo and
`esp_idf_binary` select that verified File; `esp_idf_elf` still stops at linking.
An empty list preserves unsigned behavior. `base = ":unsigned_image"` with an
explicit `chip` and nonempty `signing_keys` selects a signing variant of an
existing unsigned image instead of declaring another compile/conversion owner.
Exactly one of `config` and `base` is required. ELF/map, compilation groups and
layout are forwarded from the base; only security actions belong to the variant.
A signed base is rejected. See the
[signing contract](security.md#explicit-signed-artifacts).

```starlark
esp_idf_image(name = "image", config = ":factory", chip = "esp32c5")
esp_idf_image(name = "bootloader_image", config = ":bootloader", chip = "esp32c5")
esp_idf_partition(name = "factory_partition", image = ":image", partition = "factory")
esp_idf_partition(name = "ota_partition", image = ":image", partition = "ota_0")
esp_idf_partition(name = "bootloader_partition", image = ":bootloader_image",
                  layout = ":image", partition = "bootloader")
esp_idf_package(name = "package", partitions = [":bootloader_partition", ":factory_partition"])
esp_idf_package(name = "ota_package", partitions = [":ota_partition"])
```

Each configured config registers one native layout producer projection and table
publication action. Images forward the same `EspIdfPartitionTableInfo`, so several
image targets sharing a configured config also share its layout artifacts. The
`esp_idf_partition_table` image/config output group requests the native binary;
`esp_idf_layout_evidence` exposes its descriptor. Neither group requires image
compilation. Registration alone does not execute these actions. Normal config
DefaultInfo contains only model/support outputs; normal image DefaultInfo contains
only ELF/MAP/BIN.

Native Kconfig selects PARTITION_TABLE_FILENAME and CMake determines the actual
CSV and producer closure. Standard tables belong to the SDK inventory; custom
resources are explicit project `cmake_inputs`. Logical paths follow their project
binding, including external/generated regular Files. Conflicting destinations,
TreeArtifacts, traversal and harness collisions fail. No CSV rewriting or inferred
replacement table is performed. A requested layout without a native producer fails.

The native table action parses actual binary bytes using the selected SDK. Its
schema-3 descriptor binds source provenance, CSV/binary digests, SDK/release,
flash/layout/security settings and normalized primary bootloader/table selectors.
Normalization changes no on-device bytes.

`esp_idf_partition` requires `partition` and exactly one of `image` or `src`.
Without `layout`, an image supplies its own native layout. Optional `layout`
references another image for a distinct context; raw `src` requires that reference.
The referenced image supplies configured layout handles, not compiled artifacts.
An imported non-OS image without a table producer normally selects its app image's
layout. That explicit relation belongs to checked placement, not configuration or
compilation. SDK/chip mismatches fail.

Shared config contexts reuse the table directly. A different config owns an
`EspIdfLayoutCompatibility` action: its actual native table must match the selected
descriptor/binary. Without a producer, its physical flash/layout/security
constraints must match; unused table-source selection and filename values require
no CSV binding and are excluded from that comparison. Other layout/security
settings remain conservatively checked. It emits a schema-1 proof binding model,
selected descriptor/binary and actual native bytes when present. No table is copied or synthesized.
The placement's layout-evidence group requests only the descriptor or proof, with
no image compilation. Producer presence is determined during execution.

Applications require app partitions. Fixed-placement native policies check the
primary bootloader. Raw data cannot replace executable images or the primary table.
Empty/oversized images, unsupported encryption, unknown names, incompatible
settings and stale proofs fail. Schema-5 placement evidence binds table/model/BIN
and optional compatibility-proof digests, selected partition, bounds, policy and
output name. Package assembly recomputes the checks against declared inputs.
The partition action produces only `validation.json`, included in DefaultInfo so
a direct partition build runs the check. Its provider forwards original BIN/ELF/MAP
Files, the selector and proof. It has no `output_dir`, BIN copy or firmware aliases.
One compiled image can have several independent checked placements.

Raw-data partitions may select `signing_keys` and explicit V2 `skip_padding`.
Their `esp_idf_binary` output group requests just the selected data File, without
placement/package actions or compilation of the layout image. Another raw-data
partition may use `src = ":data_owner"` to reuse its typed BIN and signature
evidence. The receiver supplies an explicit layout and validates its own region,
not the original placement's proof; its inputs do not include that proof. Image
partitions cannot supply raw data or select signing again. Already signed data
cannot be silently signed twice. DefaultInfo remains placement validation.

Compilation and layout are independent demands until placement joins the final
BIN with layout evidence. Arrows carry artifact handles: ELF-only demand stops at
linking, and only explicit package membership requests publication.

```mermaid
flowchart TD
  C["Configuration model/support"] --> U["Compile, archive and link"]
  U --> E["Original ELF/map; ELF-only demand ends here"]
  E --> B["SDK BIN conversion"]
  C --> T["Native table/layout evidence; no image compilation"]
  T --> P["Selected placement or cross-config compatibility proof"]
  B --> V["Check placement against final BIN"]
  P --> V
  V --> K["Explicit package membership"]
  N["Demanded native auxiliary artifacts"] --> K
```

`esp_idf_package(partitions=..., output_dir=...)` requires nonempty checked
partitions with matching SDK/chip and exact layout/source/binary contracts. Sorting
only canonicalizes processing. The primary table is included once. Native
publication trees from all contributing image/layout configs supply actual
auxiliary artifacts, including OTA initialization when present. Missing producers
create no placeholder. Filename/region conflicts, overlaps and incompatible native
artifacts fail. A package consumes original image Files and validation reports as
explicit action inputs. Only this publication boundary creates stable file aliases,
using symlinks for explicit BIN/ELF/MAP artifacts. A single-partition OTA publication
uses the same package rule; its application BIN is the OTA payload, while table,
manifest and native initialization files remain package metadata/flash artifacts.
Operator settings enter no artifact actions.

### RAM Images

Select `CONFIG_APP_BUILD_TYPE_RAM=y` through an explicit defaults File on the
image's `esp_idf_config`. The usual `esp_idf_image` rule produces ELF/MAP/BIN;
`esp_idf_elf` and `esp_idf_binary` retain their existing output-group behavior.
For example, with an existing project and selected SDK:

```starlark
esp_idf_config(
    name = "ram_config",
    sdk = "@esp_idf//:sdk",
    project = ":project",
    build_system = "v1",
    defaults = ["sdkconfig.ram.defaults"],  # CONFIG_APP_BUILD_TYPE_RAM=y
)
esp_idf_image(name = "ram_image", config = ":ram_config", chip = "esp32c3")
```

This path requires the SDK's `APP_BUILD_TYPE_RAM` option and a selected native
`elf2image` producer. ESP-IDF introduced that option with automatic BIN generation
in 5.1; the 5.0 `APP_BUILD_TYPE_ELF_RAM` mode is outside this contract. SDK/chip and
CMake backend combinations still require their own integration validation. The
SDK describes RAM application builds as experimental.
See [RAM execution coverage](../../testing/ram.md#ram-image-execution) for the declared
matrix, executed cases and cache/hardware limits.

The importer preserves the SDK conversion arguments. Resolved RAM configuration
permits the absence of a flash size-check producer and records
`size_policy = {"type": "ram_application"}` in the canonical model. A matching
flash size check remains an error; missing/ambiguous conversions and unsupported
side commands still fail. There is no inferred RAM mode from a missing check.

The SDK linker checks static placement against its selected RAM regions. This
does not establish runtime stack/heap sufficiency. Use the BIN with a compatible
UART RAM loader, or the ELF with the SDK's target-specific JTAG initialization.
RAM loading is separate from the module's flash command. Checked image placement,
cross-config layout compatibility and package revalidation reject RAM images
before accessing flash settings, including for `APP_BUILD_TYPE_PURE_RAM_APP`.
Normal image builds do not request partition-table or flash-publication actions.

## Providers And Canonical Artifacts

The internal canonical model uses schema 8 and a neutral `build` profile for one
configured BUILD declaration. Project metadata fields are `project_name` and
`project_version`; SDK/package version schemas retain their upstream names.
Providers remain direct File/declaration contracts, not callable build stages.


| Provider | Contract |
|---|---|
| EspIdfSdkSourceInfo | Source root/Files and exact SDK/release identity, independent of executable capabilities |
| EspIdfToolsetInfo | Compiler/CMake/Ninja Files, complete tool inputs, host/export environment and target contract |
| EspIdfImportInfo | CMake anchor, catalog/upstream identity and complete source Files |
| EspIdfProjectInfo | Action-free project, native name/version or imported CMake inputs, declarations and logical directory |
| EspIdfComponentCatalogInfo | Root manifests, candidates, complete Files and SDK/runtime provenance |
| EspIdfDeclarationInfo | Component/resource graph, manifests and imports |
| EspIdfConfigInfo | SDK/chip, project inputs, declarations, opaque model with resolved project metadata, support and native publication tree |
| EspIdfCompilationInfo | Per-image compile-plan/generated/object/archive trees and index |
| EspIdfImageInfo | Selected final BIN, original ELF/map and model-bound size policy |
| EspIdfSigningKeyInfo | Explicit SDK/version/local private-key binding and separately derived public verification File |
| EspIdfSecurityInfo | SDK-checked selected BIN, public verification evidence and primary/ordered public keys; no private handles |
| EspIdfPartitionTableInfo | Configuration, unsigned semantic table BIN and source/layout descriptor; separate checked deployment BIN/security handles |
| EspIdfPartitionInfo | Original ELF/map and selected raw/verified BIN Files, partition/layout, placement proof, security and publication name |
| EspIdfPackageInfo | Complete Files/manifest and SDK/Python provenance, without operator capability |

Flash capability/runtime providers are private implementation details of the SDK
facade and module command; they are not exported by providers.bzl.

Providers carry data/File handles during analysis. Canonical UTF-8 JSON and logical
root tokens belong at execution process/artifact boundaries, not an analysis-time
JSON handoff chain. Recursively sorted dictionary keys preserve list order, Unicode
and content-derived settings/member identities. Configuration support and archive
indexes must be relocatable between action sandboxes. Whole models remain planning
inputs; link and image conversion consume their own canonical recipes. Per-unit
compiler recipes exclude unrelated model fields. See [serialization](../../adr/0003-sdk-metadata-import.md#canonical-serialization),
[static linking](../../adr/0004-ordinary-cc-dependencies.md#static-linking) and
[target payloads](../../adr/0011-execution-tool-cache-boundaries.md#target-payload-fingerprint).

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)

### Specific related detail

- [Image/layout decision](../../adr/0013-label-based-image-entry.md)
- [RAM-specific execution evidence](../../testing/ram.md)
- [SDK image/configuration cases](../../testing/sdk.md)
