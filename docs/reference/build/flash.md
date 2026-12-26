# Packages and operator invocation

[Documentation](../../README.md) · [Topic index](../esp-idf-build.md)

Commands use the module root unless a consumer workspace is explicitly specified.

### Flash Package And Operator Runtime

```starlark
esp_idf_image(name = "boot", config = ":bootloader", chip = "esp32c5")
esp_idf_partition(name = "boot_entry", image = ":boot", layout = ":image", partition = "bootloader")
esp_idf_package(name = "package", partitions = [":boot_entry", ":factory_partition"])
```

Packages consume nonempty checked partitions with matching SDK/chip. Execution compares
all actual table descriptors/binary hashes and revalidates placement evidence.
Different application configurations may coexist only when resolved layout and flash
contracts match. The primary table is included once as partition_table.bin.

Configure captures one output-indexed native producer DAG. Artifact bindings name
an output or declared source File, its semantic role and source provenance;
publication metadata supplies placement and validation contracts separately.
Native flash registrations discover auxiliary artifacts, independently of target
names or binary suffixes. A small SDK policy adapter identifies application,
bootloader, layout and OTA placement semantics. The app and bootloader registrations
bind to the existing Bazel image pipeline; their native compiler/linker builds and
all hardware targets are never executed by the producer adapter.

Compile, layout and publication planning select separate demands from the shared
index. Each connected native command closure becomes an independently cached action
with explicit worker tools, complete script inputs and only configuration support
it reads. Source File bindings are copied through declared artifact actions.
Layout validation consumes its own projected tree; it never depends on the complete
publication tree. Multi-output commands execute once per projected action. Stable
output identities preserve unrelated action names when another producer changes.
Unknown tools, unsupported shell commands, signing or encryption fail explicitly.

A publication tree always has a schema-2 index. An absent registration produces an
empty artifact list, with no placeholder binary. Packages gather these trees from
all image and table configurations, including the application when a bootloader sorts first.
Generic data contracts validate partition type, optional subtype, offset, encryption
and bounded or exact size. The SDK's OTA registration requires data/ota and exact
size; a filesystem or other data artifact can use a bounded size contract.
Equal native outputs deduplicate; different bytes/metadata, explicit partitions at the
same offset, path collisions and region overlaps fail. Native filenames preserve
the output's build-relative path below native/. No partition-name heuristic or
blank_ota_data target whitelist exists in package assembly.

Applications, bootloader and ordinary data remain explicit checked partitions. A
standalone OTA application BIN does not request or include initialization data.
Flashing a complete package writes every listed file, including OTA initialization
when present. DefaultInfo/runfiles contain flasher_args.json, explicit BIN/ELF/map,
partition_table.bin and the native artifact tree. The package action consumes these
artifacts and evidence plus complete selected build tools, with no operator files.
The graph has no reverse image dependencies or analysis-time reads of CMake results.
Different configuration owners may have separate actions even for equal bytes.

Run the selected SDK's local command:

```sh
bazel run @image_sdk//tools:flash \
  --@rules_esp_idf//tools:package=//app:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0
```

The executable fixes the SDK. The package label flag forwards real providers;
SDK identity, release and Python snapshot must match the command's runtime. The
port setting binds one nonempty serial device. The source `:sdk` stays independent
of executable dependencies. Each command has a dedicated implementation and binds
exactly its own capabilities. No global command dispatcher or operator registry is
involved. Consumers declare no flash rule and no runtime flag.

The manual command rejects missing package/port settings and provenance mismatches
before device access. The package flag uses Bazel's native provider forwarding
and alias semantics; packages intended as public command entry points should use
ordinary public visibility. Apparent repository aliases use normal label resolution. The package is a Bazel dependency,
never a positional program argument or string parsed into a label by the launcher.

Incoming package/runtime transitions and Python action tools clear `//tools:package`
and `//tools:port` after package target resolution. Otherwise equal direct and
command-selected packages retain normalized artifact paths. Runtime normalization
also selects local OS/CPU/ABI and snapshot Python, clears ESP machine/context/request
state and disables Python zip mode. It retains chip; cross-chip runtime preparation
reuse is not promised. Moving labels/implementations can invalidate existing
analysis/actions once without changing physical archive identities.

Operator settings are cleared before package/runtime artifact dependencies are
prepared. The port's dashed edge exists only at invocation; solid edges carry
declared artifacts and the selected local runtime. This is the boundary that
keeps a port change out of package artifact identities.

```mermaid
flowchart LR
  P["Selected package target"] --> N["Normalized package artifact dependencies"]
  N --> F["Checked package Files"]
  R["One selected local SDK runtime"] --> O["Local flash process"]
  F --> O
  D["Operator port"] -.->|"invocation environment only"| O
  O --> H["Device access on explicit invocation"]
```

Shared private helpers preserve complete runfiles, RunEnvironmentInfo and Windows
.exe/adjacent bootstrap behavior. The launcher rejects all program arguments,
validates the complete snapshot and resolves every package file before device
access. RunEnvironmentInfo freezes the port as RULES_ESP_IDF_FLASH_PORT; the process
constructs esptool --port internally. The port and operator code enter no
firmware/package/runtime artifact action. Building the command only prepares its
executable/dependencies; running it performs hardware access. See
[the command architecture](../../adr/0012-operator-local-flashing.md).

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)

### Specific related detail

- [Local command contract](../../adr/0012-operator-local-flashing.md)
- [Encryption operator contract](../../adr/0019-flash-encryption-operator-boundary.md)
