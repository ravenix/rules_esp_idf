# Native generator contracts

[Documentation](../../README.md) · [Topic index](../esp-idf-build.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Native CMake Producers

One File API/Ninja snapshot supplies compilation and native custom-command metadata.
Output/phony traversal preserves explicit, implicit, order-only and validation edges,
multiple outputs, command order and working directories. Concrete imports, SDK and
manifest references use the same late CMake interpretation. Python and CMake are
worker-selected tools; scripts/data use declared File bindings. Unknown executables,
unsupported shell syntax, missing/duplicate/cyclic producers and escaped outputs fail.
Native signing requires a separate supported key/execution contract.

Registered publication Files may also be written by a CMake UTILITY target without
an OUTPUT/BYPRODUCTS declaration, as used by the SDK SPIFFS generator. The importer
binds the exact registered output operand to one utility command from the same
File API/Ninja snapshot. Multiple matching commands fail; no script, partition or
target name selects the producer. The utility command's Ninja sentinel is not a
regular output. Existing output-addressed producers retain their identities.
`esp_idf_config` exposes `esp_idf_native_publication` for requesting these native
data artifacts without compiling firmware. Imported source/resource inventories
remain conservative Configure inputs; stable projected recipes preserve downstream
reuse when that configuration repeats.

FATFS raw and wear-levelling producers use the same binding. SDK default timestamps
remain unchanged. For `PRESERVE_TIME`, declare `esp_idf_config(file_timestamp = ... )`
with nonnegative UTC Unix seconds. This explicitly supplies one timestamp for the
input files/directories; it does not preserve undeclared host ctime. The SDK's FATFS
generator receives that metadata through a scoped Python adapter, with UTC date
conversion on every host. Missing metadata fails before generation. The setting is
bound only to affected publication recipes, outside Configure and firmware actions.

Compile-order phony aliases may name CMake-created directories whose `OBJECT_DIR`
metadata matches actual compiler outputs. These build-tree directories introduce
no generated File or recipe. Missing/unrelated paths and direct generator File
dependencies still require their ordinary producer bindings.

EspIdfGeneratorPlan selects active component producers and emits one canonical recipe
per connected closure. Directory-action expansion schedules independent
EspIdfGenerateSources actions without creating labels or parsing JSON in Starlark.
Each action receives only its recipe, complete source/configuration bindings and
selected tools/runtime. Native mbedTLS bundle generation and target_add_binary_data
embedding use this path; the partition chain remains separately demand-driven.
Ninja/CMake never execute a hidden build. Existing linker-specific recipes retain
their archive-dependent link stage.

Stable relative aliases prevent random scratch paths from entering native assembly
comments. Native outputs are checked as regular Files inside their producer's
scratch tree and copied into declared artifact trees. Consumers use bounded lexical
artifact paths and accept Bazel's sandbox symlinks for declared input Files;
package placement, size and byte validation remain mandatory. Support copying and
generated regular Files feed the existing compiler input projection.
Payload changes can rerun their own closure and dependent units;
unrelated producer recipes remain byte-identical. Complete tool/runtime changes
can still invalidate broadly. No persistent workspace or private cache is added.

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)

### Specific related detail

- [Generator closure/cache boundaries](../cache/generators.md)
- [Original filesystem example](../../../examples/esp-idf/storage/filesystem_images/README.md)
