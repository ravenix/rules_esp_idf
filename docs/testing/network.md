# Network isolation and positive controls

[Documentation](../README.md) · [Topic index](../testing.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Network Isolation And Controls

```sh
bazel test //tests/repositories:esp_idf_network_policy_test
```

The Linux x86-64 regression uses a reachable TCP listener on the host's non-loopback
interface, not an Internet service. Its first nested Bazel command builds an image
with empty output/download/action caches and disabled repository-contents reuse.
Bazel can provision dependencies while productive subprocesses cannot reach the
listener. Synthetic configure/generate/plan/link/image entries and the child
compiler/archive driver all attempt the connection. The test requires actual
execution of all sixteen productive mnemonics, including expanded templates and
security planning, signing, public-key extraction and signature verification.

For each mnemonic, a separate control removes only its `block-network` execution
requirement, disables disk caching and requires the deliberately poisoned operation to fail because it can
reach the listener. These controls also verify propagation through action templates.
The test forces `linux-sandbox` with default networking enabled, so unrelated default
disconnection or a processwrapper fallback cannot masquerade as enforcement.
The host must permit Linux user/network namespaces and have a non-loopback route.

The reachable control rules out an unreachable listener as the cause of denial.
Both branches attempt the same connection; the control removes only the tested
restriction and disables transport-cache reuse. Their combined outcomes establish
the local sandbox boundary, rather than a successful build alone.

```mermaid
flowchart TD
  L["Reachable host-interface listener"] --> R["Identical connection attempt in each productive mnemonic"]
  R --> B["block-network retained; actual execution required"]
  R --> C["Remove only block-network; disk cache disabled"]
  B --> D["Connection denied; guarded build succeeds"]
  C --> E["Connection reaches listener; poisoned operation fails"]
  D --> P["Combined evidence for this tested sandbox"]
  E --> P
```

The complete sixteen-mnemonic test and its individual reachable controls executed
successfully on Linux x86_64 with nested Bazel 9.0.2 and 9.3.1. The action-template
cache fixture also passed on both versions. Nested fixtures copy module runfiles
to regular files in an isolated workspace; they do not depend on symlinks back
into an outer Bazel runfiles tree.

This proves the local external-network boundary and child-process inheritance for
these stages, not arbitrary platform/remote isolation or a full SDK. Sandbox-local
localhost is permitted. The real-SDK build/cache probe exercises productive policy
with CMake, generators, size checking and packaging. The explicit SDK network test
poisons an imported component with both CMake `file(DOWNLOAD)` and an
`execute_process` Python connection, then verifies each with its own reachable
control after removing only Configure's restriction and disabling disk caching:

```sh
bazel test //tests/integration:esp_idf_network_test
bazel test //tests/integration:esp_idf_network_test --test_arg=--build-system=v1
```

It builds real checked application/bootloader images twice and asserts unchanged
reuse and zero productive listener connections. The test is Linux x86-64 and manual;
its moving constraints feed the generated snapshot while immutable SDK/tool
downloads retain integrity verification. Only executed combinations establish native compatibility. Repository/integration test harnesses deliberately
retain `requires-network` for their nested provisioning. Remote transport remains
separate; `--repository_disable_download` alone cannot block repository subprocesses.
Policy/environment/runtime changes can invalidate actions broadly; measure subsequent
steady-state reuse separately from implementation-upgrade invalidation.

## Related contracts

- [Architecture decisions](../adr/README.md)
- [Build reference](../reference/esp-idf-build.md)
- [Cache boundaries](../reference/esp-idf-cache-audit.md)
- [Validation and limitations](../testing.md)
