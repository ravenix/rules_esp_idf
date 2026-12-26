# RAM image validation

[Documentation](../README.md) · [Topic index](../testing.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## RAM Image Execution

```sh
bazel test //tests/integration:esp_idf_ram_tests --local_test_jobs=1 --test_timeout=7200
```

The named RAM cases declare SDK 5.1.7/ESP32-C3/v1, 6.1/ESP32-C5/v1,
6.1/ESP32-C5/v2 and 6.1/ESP32-S3/v1. Each materializes an independent consumer
from `tests/fixtures/ram` and starts with an ordinary image build in an isolated
output base. Native and imported projects each build RAM and pure-RAM variants.
The probe checks resolved Kconfig and image policy, nonempty ELF/MAP/BIN, allocated
ELF sections against the native linker's memory declarations, executable entry-point
membership and the BIN header/entry point and declared initialized payload. ELF
parsing uses the reviewed pyelftools dependency. This inspection is not a complete
BIN loader or runtime-memory proof.

An unslimmed execution profile distinguishes actual compiler/archive/link/image
spawns from registered actions. A separate aquery traverses ordinary image artifact
dependencies and checks the absence of publication dependencies and preservation
of `block-network`; it does not expose expanded compiler/archive actions. An
unchanged build must execute no spawns and preserve output hashes. A defaults
change from RAM to the ordinary application build type requests only configuration
and must replace the resolved RAM policy with `app_partition`; returning to the
original defaults must restore ELF/BIN bytes. A separate flash configuration must
still publish its ordinary application image. RAM and pure-RAM image/layout
compatibility requests must fail with the explicit RAM diagnostic. A retained
2 MiB BSS object must fail at native linking before conversion. These checks do
not load or execute firmware.

Native linking also uses `map_directory`. The graph assertion therefore requires
the visible `EspIdfLinkPlan` and `EspIdfLinkOutputs` boundaries rather than an
expanded `EspIdfLink` child absent from Bazel's aquery serialization. Actual link
execution remains required in the initially empty-cache build profile, alongside
compilation, archive and conversion. Graph reachability and executed processes
retain separate responsibilities. Static graph metadata establishes neither
actual linking nor process network isolation; execution profiles and the
[reachable network controls](network.md) own those claims.

The cases above are declared integration coverage. Executed results and any
SDK/backend restrictions must be recorded separately; they do not establish the
entire supported SDK/chip/worker matrix or hardware behavior.
An optional `--test_arg=--action-cache=/path/to/cache` reuses a caller-selected
action cache for adapter/debug replay. The report marks this with
`reused_action_cache`; first-build compiler/archive/link/conversion execution is
required only with the default initially empty private action cache. All artifact,
unchanged-build, placement and overflow checks still apply to replay runs.

Executed on Linux x86_64 with Bazel 9.3.1:

| SDK | Chip | CMake | Executed coverage |
| --- | --- | --- | --- |
| 5.1.7 | ESP32-C3 | v1 | Complete RAM probe, with a caller-selected action cache |
| 6.1 | ESP32-C5 | v1 | Complete RAM probe, with a caller-selected action cache |
| 6.1 | ESP32-C5 | v2 | Complete RAM probe, with a caller-selected action cache |
| 6.1 | ESP32-S3 | v1 | Complete RAM probe, with a caller-selected action cache |

The completed probes validate all four native/imported RAM/pure-RAM variants,
normal flash publication, both RAM placement rejections, RAM-to-flash policy
selection and restoration, unchanged outputs and the native linker overflow
failure. This matrix records artifact/configuration compatibility, not current
per-unit action counts or cache qualification for every row. The per-unit/archive/
link-template evidence below owns that claim for its exact selected combination.
Replay does not establish an empty-action-cache run of every stage or another
SDK/chip/backend combination. Hardware loading and runtime stack/heap sufficiency
remain untested.

## Per-Unit, Archive And Link-Template Qualification

The current native pipeline completed the full
`//tests/integration:esp_idf_ram_v61_v2_test` on Linux x86_64 / Bazel 9.3.1 /
SDK 6.1 / ESP32-C5 / CMake v2. Native and imported projects each produced RAM and
pure-RAM ELF/MAP/BIN sets, with all resolved-policy, allocated-section, entry-point
and binary payload inspections passing. The visible link-plan/output graph
boundaries and absence of flash-publication dependencies also passed.

An initially empty private action-cache image request executed 4 Configure,
1,340 compiler, 174 archive and 4 link/conversion actions each, produced all four
inspected artifact sets and passed unchanged-byte checks. The complete probe
explicitly reused those action results through a caller-selected cache: its first
request reported 1,554 disk-cache hits and no productive ESP-IDF processes. This
is a qualified image-build plus full replay scenario, not an empty-cache execution
of every later stage or evidence for another matrix selection.

| Complete probe phase | Executed result |
|---|---|
| Unchanged RAM images | No productive ESP-IDF processes; all four artifact hashes retained. |
| Normal flash publication | 512 compiler, 56 archive and one Configure/link/conversion chain; a checked ordinary application package and native table were produced. |
| RAM and pure-RAM placement | Both requests rejected with the explicit RAM placement diagnostic; no flash image or package was published. |
| RAM-to-flash defaults | Exactly one Configure; resolved policy became `app_partition`. |
| Defaults return | No productive ESP-IDF processes; original ELF/BIN hashes restored. |
| Retained 2 MiB BSS | Exactly one compiler/archive/link chain failed at native linking; no conversion executed. |

All stages of the complete probe passed, including expected failures. Its report
marks `reused_action_cache = true`. These measurements do not requalify every
SDK/backend/host entry in the broader matrix, establish remote cache transport or
load/execute firmware on a device.

## Related contracts

- [Architecture decisions](../adr/README.md)
- [Build reference](../reference/esp-idf-build.md)
- [Cache boundaries](../reference/esp-idf-cache-audit.md)
- [Validation and limitations](../testing.md)
