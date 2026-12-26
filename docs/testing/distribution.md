# Release archives and standalone CI

[Documentation](../README.md) · [Topic index](../testing.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Release Archives

Every catalog entry has a manual public-API source test. It downloads the pinned
full SDK archive and current series constraints, verifies SDK integrity and checks the SDK's
numeric version metadata without resolving Python or compiling image:

```sh
bazel test //tests/integration:esp_idf_release_archives_tests --local_test_jobs=1
```

This suite downloads large archives. Select an individual entry, such as
`//tests/integration:esp_idf_release_v5_0_test`, to validate one release. Successful
source validation is separate from native build and execution-cache evidence.

## Standalone CI And Distribution

`.github/workflows/ci.yaml` runs from the module as repository root. The ordinary
Ubuntu job checks pinned Buildifier formatting/lint, small unit/analysis suites,
repository/archive tests and generated API/release outputs. It uploads the API
and tar archive, extracts that archive into a new tree and runs the small suites
and API generation there. This checks independence from the original checkout.

`//tests/distribution:esp_idf_host_archive_test` executes
`//tests/host_testing:esp_idf_host_tests` from an independently extracted release
archive with explicit development SDK selections 6.1 and 6.1.1. It checks every
suite target's JUnit, including two unmodified SDK Unity cases and three positive
FreeRTOS example entry-path cases without skipped results. The archive owns all
adapter, fixture and fake sources; SDK Files come from its normal public source
selection. Mutation of the development selection affects only that private tree,
never a consumer checkout or SDK extraction. Reports identify each SDK result.
This is host execution and does not qualify a scheduler, device or whole SDK
Linux application. The regular CI job runs this check on both declared Bazel
versions and includes the host suite in the root and extracted small checks.
[Host evidence](host-unit-tests.md) records actual completed executions separately
from these workflow declarations.

Executed on 2026-12-26: the archive host test passed under Bazel 9.3.1 on
Linux x86_64 with SDK 6.1 and 6.1.1, executing all eight suite targets afresh for
each selection (`--nocache_test_results`). Separately, all eight targets passed
with SDK 6.1 / Bazel 9.0.2 from the module checkout. This does not claim that
the entire declared CI matrix, other operating systems or hardware were executed.

The manual `workflow_dispatch` SDK job runs `//tests:esp_idf_sdk_tests`,
`//tests/integration:esp_idf_build_systems_tests` and
`//tests/integration:esp_idf_examples_test` with serialized local test jobs.
The SDK suite includes the isolated host/firmware cache probe. The complete SDK
source archive suite is a separate explicit invocation.
A declared matrix case or workflow definition is not proof of a successful run.
Publishing a release/registry entry and flashing a device are separate tasks;
the normal workflow does neither. Consumers own their application CI/deployment.

## Related contracts

- [Architecture decisions](../adr/README.md)
- [Build reference](../reference/esp-idf-build.md)
- [Cache boundaries](../reference/esp-idf-cache-audit.md)
- [Validation and limitations](../testing.md)

See [security, encryption and TEE evidence](security.md) for native artifact
and cache qualification, separately from archive and CI checks.
