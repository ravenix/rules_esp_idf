# Independent examples and OTA equivalence

[Documentation](../README.md) · [Topic index](../testing.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Independent Migration Projects

```sh
bazel test //tests/repositories:esp_idf_example_archive_cache_test
bazel test //tests/integration:esp_idf_examples_test --local_test_jobs=1 --test_timeout=7200
```

The local HTTP archive regression exercises the supported independent-source
alternative, not a second download required by these examples. It checks shared
download bytes across independent modules, then contents reuse after deleting
producer output bases with an empty download cache and unavailable origin.
`//tests/repositories:esp_idf_releases_test` also checks that the public source
alias resolves to the selected SDK's existing repository, including real File
labels for repository-side consumers. Neither fixture compiles a real SDK.

`//tests/unit:esp_idf_examples_contract_test` parses the nine standalone MODULE/BUILD
files without invoking Bazel. It checks source aliases, explicit chip settings,
local target references, normal target selection, publication names and complete
owned release inputs. Resource binding/generator/planning unit tests cover regular
generated inputs, symbols, NUL/length, collisions, dependency diamonds, local
interfaces and SDK optimization flag preservation. These are not real image builds.

The manual real-SDK suite copies one example at a time from the release archive,
replaces its development rules selection with the reviewed archive override, and
builds without parent/sibling project files. Default SDK/chip/system are
6.1/ESP32-C6/v2. The suite checks packages, production/disabled variants, unchanged
hashes, resource bytes/lengths, plugin retention and disabled symbol exclusion.
Artifact inspection uses the published `factory_partition` Files: cached intermediate
image outputs need not be materialized. Original sources come from the explicitly
selected SDK source repository; no second source archive is requested.

File-serving and plugin probes copy only their mutation inputs into the private
project, rewrite the corresponding BUILD references, establish a rebound baseline,
then edit and restore them. They never mutate the SDK tree. Logs distinguish actual
execution from disk/remote cache hits. Every stage retains compact execution logs
with complete input inventories and an unslimmed profile identifying actual local
processes. A per-invocation nonce prevents an
explicitly warm cache from satisfying an edit before it executes.

Select one case, for example
`bazel test //tests/integration:esp_idf_example_plugins_test`.
Each project has a separate timeout/output base. `--test_arg=--repository-cache=...`
requests warm verified-download reuse; `--test_arg=--disk-cache=...` retains action
results; `--test_arg=--report-dir=...` retains reports outside the checkout.
`--test_arg=--spawn-strategy=local` is a recorded diagnostic alternative to default
sandboxed execution and supplies no process-network-isolation evidence.

Direct unit coverage of the local-interface/resource API and SDK source alias does
not establish that this source revision passes the real-SDK matrix. Full native
execution and the distribution/API builds require their separate Bazel checks.
The file-serving and plugin cache regressions enforce these boundaries after
binding mutation inputs into their private project:

| Private fixture edit | Required boundary |
|---|---|
| HTTP application source | No Configure; exactly one compiler action. |
| HTTP favicon payload | No Configure; exactly one resource producer. Complete candidate scopes can also invalidate the generated assembly and its C owner. |
| Plugin linker fragment | No Configure or compiler actions; link work executes. |
| Restored source/resource/fragment | Baseline image hash returns without compiler execution. |

The file-serving fixture's recorded favicon change executes one resource producer
and two compiler actions: its generated assembly and the C owner whose conservative
candidate scope declares the payload and embedded assembly. Restoring either the
C source or favicon recovers the baseline image through cache hits without compiler
execution. The tests distinguish actual spawns from cached records. Assertions and
retained execution logs establish fixture behavior for the selected revision, SDK,
chip, lifecycle and spawn strategy; they are not universal action budgets.

Shared SDK source reuse does not promise cross-project object sharing, offline
Python resolution, worker execution or hardware acceptance. Changes inside mutable
SDK trees retain their broader Configure invalidation boundary. Implementation
upgrades may invalidate complete runtime/tool-dependent actions even when models
are equal; measure steady-state edits separately.

### Executed Base-Example Qualification

All nine base projects completed successfully from the generated release archive
on Linux x86_64 / Bazel 9.3.1 / SDK 6.1 / ESP32-C6 / CMake v2. Each used its own
isolated project/output base, the same explicitly selected download/action caches
and default sandboxed execution. The caller-selected action cache was shared
between cases; these are validation runs, not empty-cache benchmarks. The tested
archive contains the same productive rules/runtime inputs as the support overview;
documentation-only additions do not expand its native qualification.

The target for each case is `//tests/integration:esp_idf_example_<case>_test`.
First-request counts below distinguish disk reuse, actual sandboxed processes and
internal actions. They are fixture observations, not compiler counts or universal
budgets.

| Case | Independent project | Disk hits | Sandboxed processes | Internal actions |
|---|---|---:|---:|---:|
| `hello_world` | [Hello World](../../examples/esp-idf/get-started/hello_world/README.md) | 729 | 17 | 55 |
| `nvs_rw_value` | [NVS read/write](../../examples/esp-idf/storage/nvs/nvs_rw_value/README.md) | 731 | 35 | 55 |
| `exceptions` | [C++ exceptions](../../examples/esp-idf/cxx/exceptions/README.md) | 90 | 656 | 55 |
| `station` | [Wi-Fi station](../../examples/esp-idf/wifi/getting_started/station/README.md) | 91 | 893 | 56 |
| `file_serving` | [HTTP file server](../../examples/esp-idf/protocols/http_server/file_serving/README.md) | 96 | 994 | 58 |
| `native_ota_example` | [Native OTA](../../examples/esp-idf/system/ota/native_ota_example/README.md) | 92 | 955 | 62 |
| `multi_config` | [Multiple configurations](../../examples/esp-idf/build_system/cmake/multi_config/README.md) | 214 | 1,112 | 63 |
| `conditional_component` | [Conditional components](../../examples/esp-idf/build_system/cmakev2/features/conditional_component/README.md) | 223 | 1,103 | 63 |
| `plugins` | [Plugins and linker fragments](../../examples/esp-idf/build_system/cmake/plugins/README.md) | 0 | 752 | 55 |

Every unchanged request ran only one internal action, executed no spawns and
retained the published application BIN hash. All packages built successfully;
multi-config also built its production image, and the conditional case built
the disabled image. ELF inspection found both active conditional functions and
neither disabled implementation. The plugin array retained both descriptors and
all four registration/greeting symbols. HTTP binary resources and the OTA TEXT
certificate matched their declared source bytes, NUL policy and length symbols.
C++ exception sources compiled and linked with the original selected SDK defaults;
this is not runtime exception or device behavior validation.

Both incremental probes completed all phases. The HTTP source edit executed
exactly one compiler action without Configure; the favicon edit executed one
resource producer and two dependent compilers under the existing conservative
bindings. Plugin fragment edits executed no Configure/compiler actions and did
execute native linking. All source/resource/fragment returns restored their rebound
baseline image without compiler execution. Complete per-phase execution logs and
profiles distinguish actual processes from action/disk reuse.

The four filesystem/signing/TEE publication examples have separate
[SDK 6.1 / ESP32-C5 / v1 execution evidence](security.md). The nine cases above do
not establish cross-worker cache transport, Wi-Fi association, HTTP/TLS exchanges,
NVS persistence, OTA deployment or hardware boot. The matched original OTA size
comparison below remains outstanding despite the successful derived-layout build.

### OTA Size Equivalence

The standalone Wi-Fi/debug publication profile derives three 1.25 MiB slots
from the original two-OTA CSV, whose application slots are 1 MiB. Package bounds
and overlap checks remain mandatory. This explicit profile is not evidence of
size equivalence with a matched upstream CMake build. The original layout requires
its own package validation before the derivation can be removed.

SDK `Kconfig` defaults to debug optimization. The original OTA `sdkconfig.defaults`
selects 4 MiB flash and two OTA slots, not size optimization. Its `sdkconfig.ci`
selects size optimization and TLS-client-only but also Ethernet and modified OTA
checks. Loading it wholesale would change the selected application profile.
Native C/CXX/ASM compilation uses imported SDK application/per-component options;
ordinary source-bridged C++ libraries separately follow Bazel compilation mode.
Unit checks exercise native `-Og`, `-Os`, `-O2` and `-O0` preservation in all three
languages, not resulting flash consumption.

Before removing the layout derivation:

1. Match SDK source integrity, compiler, chip, CMake lifecycle, effective Kconfig,
   managed versions and enabled connection modes between original and native builds.
2. Compare full compile/link arguments and ordering, including optimization,
   function/data sections, GC, forced symbols and scoped whole-archive requests.
3. Compare active components with the original minimal-build request. A catalog
   entry is availability, not an instruction to link every SDK component.
4. Attribute differences through map files, retained archive members and
   flash-loaded sections; ELF debug/file size is not image flash consumption.
5. Fix a demonstrated adapter/profile discrepancy. If the matching original debug
   profile also exceeds 1 MiB, choose and document an explicit size profile.
6. Require a package build with the original CSV and unchanged bounds/overlap
   checks before removing `example_partitions.bzl`.

The comparison remains an explicit outstanding SDK validation obligation. Neither
larger partitions nor an unconditional global size flag resolves its cause.

## Related contracts

- [Architecture decisions](../adr/README.md)
- [Build reference](../reference/esp-idf-build.md)
- [Cache boundaries](../reference/esp-idf-cache-audit.md)
- [Validation and limitations](../testing.md)
