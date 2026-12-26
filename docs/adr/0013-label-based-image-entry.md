# ADR 0013: Images, Native Layouts And Checked Publication

## Status

Accepted. Configurations, images, checked placements and packages form an explicit
forward artifact graph with separately cached actions.

## Decision

`esp_idf_image(config=..., chip=...)` owns generation, planning, independent
compiler/archive templates, linking and BIN conversion. Project declarations own
all native, imported, ordinary and resource roots. DefaultInfo contains ELF/MAP/BIN
under `<image-target>/<image-basename>.*`. Project names and versions remain native
metadata rather than analysis-time output naming inputs. `esp_idf_elf` stops at
linking; `esp_idf_binary` requests conversion.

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

The config's `esp_idf_native_publication` output group requests its native data
producers without an image compilation dependency. A registered output may be
written by a CMake utility command without native OUTPUT/BYPRODUCTS metadata.
Only a unique exact file operand in a UTILITY target from the same snapshot can
establish that binding. Ambiguous matches fail. Utility command sentinels do not
become regular outputs, and target/script/partition names do not select producers.
Unregistered utility commands remain outside the publication demand.

Publication inputs that use FATFS PRESERVE_TIME require an explicit nonnegative
UTC Unix `file_timestamp` on the config. The SDK generator consumes this declared
uniform file/directory metadata through a scoped adapter instead of host ctime.
It remains a separate publication-plan input, excluded from Configure and compiler
inputs. Standard SDK timestamp mode receives no extra binding. No persistent input
view, input-file mutation or private timestamp cache is introduced.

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

Application flash policies require app partitions. Fixed-placement native policies
check the primary bootloader. Raw data cannot replace executable images or the
primary table.
The resolved `ram_application` image policy rejects checked flash placement,
cross-config image/layout compatibility and package revalidation before accessing
flash configuration fields. It grants no flash-publication capability. Raw
ELF/MAP/BIN builds retain demand-driven layout/publication separation.
Empty/oversized images, unsupported encryption, unknown names, incompatible
settings and stale proofs fail. Schema-5 placement evidence binds table/model/BIN
and optional compatibility-proof digests, selected partition, bounds, policy and
output name. Package assembly recomputes the checks against declared inputs.
The partition action produces only `validation.json`, included in DefaultInfo so
a direct partition build runs the check. Its provider forwards original BIN/ELF/MAP
Files, the selector and proof. It has no `output_dir`, BIN copy or firmware aliases.
One compiled image can have several independent checked placements.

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

## Chip And Execution Contexts

An image's incoming transition supplies its literal chip before project/config
analysis. The same config can have one configured instance per chip and remaining
Bazel configuration. No action output creates labels or selects. Execution platform
selection is independent. Normal visibility, testonly, tags and supported source
producer contracts apply to all dependency edges.

The explicit chip attribute is nonconfigurable because an incoming transition
reads it before selects resolve. The public `//:chip` setting supports direct
config requests; images establish it without command-line flags.

## Cache And Validation Limits

Several publication targets should reference one image label when they share its
compiled artifacts. Distinct image labels own distinct output paths, even with
equal settings. Config reuse does not imply object interning. Package/output names
never select chip, SDK, project or compilation ownership. Operator package/port
settings are normalized away at artifact/runtime boundaries.

Analysis tests check separate actions, independent config/layout inputs, shared/different chip
instances and missing or mismatched providers. Unit tests check exact layout,
placement and package evidence. These checks do not establish executed compiler
cache hits, cold initialization, network isolation or full SDK/worker/hardware
compatibility. Those require the explicit separate execution suites.
