# Acquisition and process isolation

[Documentation](../../README.md) · [Topic index](../esp-idf-build.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Network And Process Boundaries

Every productive `EspIdfConfigure`, `EspIdfGeneratorPlan`, `EspIdfGenerateSources`, `EspIdfCompilePlan`,
expanded `EspIdfCompile`/`EspIdfArchive`, `EspIdfLink`, `EspIdfImage`,
`EspIdfPartitionTable`, `EspIdfOtaData`,
`EspIdfPartition` and `EspIdfPackage` subprocess consumes declared local
inputs. `block-network` is registered on ordinary actions and all three directory-action
templates. Their children have the same sandbox boundary. There is no per-image
online option, package installation, Git update or missing-source download fallback.
The public rules/providers, JSON/response protocols, mnemonics and output paths do
not select different network policies.

CMake and preliminary Kconfig receive `IDF_COMPONENT_MANAGER=0`,
`IDF_COMPONENT_CHECK_NEW_VERSION=0` and `IDF_SKIP_CHECK_SUBMODULES=1`.
CMake applies these after tool exports; manifest parameters cannot override them.
Both generated harnesses and explicit imported projects consume complete source
inventories. An imported `FetchContent`, `file(DOWNLOAD)` or child downloader is
not a supported way to supply missing dependencies. Provision those sources first
and adapt the import. SDK v1/v2 submodule auto-initialization is disabled; incomplete
SDKs fail instead of modifying shared extractions or a consumer checkout.

| Operation | Owner and network behavior | Reuse and mitigation |
|---|---|---|
| Bzlmod dependencies and SDK archives | Repository evaluation; access when unavailable locally | Reviewed hashes, mirrors and Bazel downloads/contents caches |
| SDK constraints | Local live repository; mutable upstream URL or explicit file | Current bytes feed resolution; observed provenance is recorded; failures are fatal |
| Compiler/CMake/Ninja | Hash-bound physical repositories | Keep selection, image policy and compatibility outside extraction load closures |
| Python interpreter/bootstrap | Public rules_python repositories | Reviewed artifacts and explicit interpreter/host selection |
| SDK Python resolution | Local live repository; index refresh on first selected access after server restart | Equal canonical locks preserve snapshots; failure never falls back to old pins |
| Python wheels and permitted source builds | SDK-owned artifact/install repositories; public rules_python bootstrap | Locked backends, hashes and isolated provisioning; no firmware action installs packages |
| Component registry metadata and Git refs | Configuration-independent extension discovery | Observed catalog and explicit refresh; independent from Python freshness |
| Component archives | Extension staging then immutable physical repository | Upstream tree hash and full archive SHA-256 are distinct; first discovery may need network before archive hash is known |
| Git components/submodules | Repository staging and commit-pinned physical materialization | Staging can repeat acquisition; immutable archives/mirrors are an explicit alternative |
| Active component solving | BUILD configure, closed declared catalog | Missing/conflicting candidates fail without registry/cache fallback |
| CMake and SDK generators | BUILD actions, including imported code and child processes | No required external network; complete declared sources and sandbox enforcement |
| Compile/archive/link/image/check/package | BUILD actions | Individually cached work and complete selected tools/runtime |
| Repository/integration test harnesses | Explicit `requires-network` test actions | Nested Bazel can fetch; inner image processes retain the productive policy |
| Remote cache/execution transport | Bazel client and execution service | Infrastructure networking remains available outside the tool sandbox |
| Flashing | Explicit operator invocation after package build | Device/runtime isolation; building a package never accesses hardware |

`block-network` prevents external access only with a supporting sandbox; localhost
within that sandbox is allowed. Standalone execution and unsupported sandbox backends
do not provide enforced isolation. Remote execution operators must supply and validate
the corresponding worker policy. The semantic no-acquisition contract applies to all
supported execution hosts; an enforced-isolation claim requires execution evidence
for that particular platform. Do not use `local`, `no-remote` or `no-cache` to implement
this policy. Consumer/CI action dependencies outside these rules own their own policy.

Firmware tools consume declared local inputs inside the enforced sandbox;
repository evaluation and Bazel transport have separate network responsibilities.
Solid arrows carry inputs/results. The dashed edge shows infrastructure transport
outside the tool sandbox. Repository evaluation remains demand-driven, so the
input edge does not imply a global acquisition-before-BUILD time barrier.

```mermaid
flowchart LR
  R["Repository evaluation: acquire declared sources and refresh Python"] -->|"declared local inputs"| A
  subgraph S["Productive tool sandbox; enforcement requires worker support"]
    A["Configure, generators, compiler and publication"] --> O["Artifacts"]
    A -->|"external tool connection"| X["Denied with supporting sandbox"]
  end
  T["Bazel client/execution service"] -.->|"remote cache/execution transport outside sandbox"| C["Infrastructure service"]
```

A populated action/download cache does not disable live Python refresh. `--nofetch`
and vendoring are outside that freshness guarantee. `--repository_disable_download`
is not a network firewall: repository `ctx.execute` programs can still access the
network. A fully offline restarted Bazel command is not promised by this API.
See [testing](../../testing/network.md#network-isolation-and-controls) for executed controls
and [cache identity](../esp-idf-cache-audit.md) for invalidation boundaries.

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)

### Specific related detail

- [Network denial and reachable controls](../../testing/network.md)
- [Cache evidence limits](../cache/verification.md)
