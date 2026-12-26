# Testing rules_esp_idf

Choose checks for the contract being changed. Unit and analysis tests exercise
SDK-free behavior and action declarations; repository fixtures test provisioning;
real-SDK cases establish native build and cache behavior for their executed
combinations. Hardware and remote-worker acceptance require their own evidence.

[Documentation](README.md) · [Contribution workflow](../CONTRIBUTING.md)

<a id="current-validation-scope"></a>

The [validation scope](testing/overview.md) explains these responsibilities and the
limits of each level. Commands run from this module root unless a fixture or
consumer workspace is specified.

## Contracts And Isolated Fixtures

<a id="small-contract-suites"></a>

- [Small contract suites](testing/contracts.md) gives the unit and Starlark-analysis
  commands, their coverage and the current documentation contract/link checks.

<a id="first-build-and-manifest-contracts"></a>
<a id="python-provisioning-checks"></a>

- [Repository and Python checks](testing/repositories.md) covers cold first builds,
  source catalogs, live resolution, constrained snapshots and isolated provisioning.

<a id="per-unit-action-template-regression"></a>
<a id="compiler-inspection-and-startup-measurement"></a>

- [Action templates and compiler startup](testing/templates.md) tests expanded
  unit/archive actions, edit/return/disk replay and separately measured tool costs.

<a id="network-isolation-and-controls"></a>

- [Network isolation](testing/network.md) describes actual sandbox denial tests and
  reachable controls, including template children and native imported CMake.

## Native Builds And Feature Coverage

- [Unity host validation](testing/host-unit-tests.md) distinguishes actual SDK
  source compilation and host execution from ESP firmware and hardware results.

A declared case, successful analysis and an executed SDK build establish different
claims. Read each case's SDK/chip/backend/host matrix before extending its result
to another combination.

<a id="image-fixture-and-coverage"></a>
<a id="configuration-and-table-execution"></a>
<a id="project-metadata-execution"></a>
<a id="cmake-v1v2-compatibility-matrix"></a>

- [SDK and backend execution](testing/sdk.md) records image fixtures, independent
  configurations, native tables, project metadata and CMake v1/v2 compatibility.
- [Native data and certificate producers](testing/data.md) checks filesystem/NVS
  payloads, native generator lifecycles and their independent edit/return/replay.

<a id="independent-migration-projects"></a>
<a id="ota-size-equivalence"></a>

- [Independent examples](testing/examples.md) covers isolated consumer builds,
  symbols/resources/publication checks and the matched OTA size comparison.

<a id="ram-image-execution"></a>

- [RAM images](testing/ram.md) specifies executed conversions, load/size-policy
  checks and the remaining SDK and hardware limits.
- [Signing, encryption and TEE](testing/security.md) records interoperability,
  failure cases, key/body/interface edits and measured cache behavior.

## Diagnostics And Distribution

<a id="direct-diagnostics-and-evidence-levels"></a>

- [Diagnostics and evidence](testing/evidence.md) explains direct probes, raw
  action/log inspection, normalization and the scope of execution/cache claims.

<a id="release-archives"></a>
<a id="standalone-ci-and-distribution"></a>

- [Release archives and CI](testing/distribution.md) covers source packaging,
  independent extraction, generated API checks and the standalone CI workflow.
