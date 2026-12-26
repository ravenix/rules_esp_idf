# ESP-IDF Build Reference

`rules_esp_idf` builds images from explicit SDK, project and configuration inputs.
MODULE supplies source and runtime capabilities; BUILD selects projects, chips,
components and artifact targets. CMake interprets those declarations in build
actions, and Bazel executes the resulting artifact stages.

[Documentation](../README.md) · [Consumer setup](../migration.md)

Use the [feature support overview](esp-idf-support.md) to check which ESP-IDF
workflow is implemented, its native qualification and remaining limits before
choosing declarations below.

All native ESP chips compatible with the selected SDK use the same public rules.
Chip and optional-feature eligibility follow SDK metadata and resolved capabilities,
as specified by [SDK-derived machine semantics](../adr/0009-sdk-derived-machine-toolchains.md).
Examples and measured test selections do not define a chip support whitelist.

The [public API inventory](esp-idf-api.md) collects BUILD declarations,
MODULE extensions, provider types, artifact selections and operator commands.
The topic pages below explain their detailed behavior and cache boundaries.

## SDK, Sources And Execution

Start with the SDK and source declarations. Execution-host selection determines
which tools can run the build; the firmware chip remains a separate choice.

<a id="build-entry-and-prerequisites"></a>
<a id="module-and-build-ownership"></a>

- [Setup and SDK ownership](build/setup.md) covers prerequisites, the first build,
  explicit SDK registration and the SDK's public labels.

<a id="independent-upstream-example-sources"></a>
<a id="sdk-source-files-and-native-inputs"></a>
<a id="manifest-source-catalogs"></a>

- [Sources and manifest catalogs](build/sources.md) explains original SDK/example
  Files, complete input inventories and the separation between possible source
  candidates and the active BUILD dependency graph.

<a id="execution-platforms-and-sdk-owned-python"></a>
<a id="dependency-resolution-and-materialization"></a>
<a id="index-configuration-and-freshness"></a>
<a id="package-and-local-operator-ownership"></a>
<a id="release-selection-and-local-sources"></a>

- [Python runtimes](build/python.md) describes live constraints/index resolution,
  stable snapshots, interpreter overrides and worker/runtime ownership.

<a id="host-platforms"></a>

- [Platforms](build/platforms.md) distinguishes repository hosts, execution workers,
  firmware targets and the local operator, including supported host prerequisites.

<a id="network-and-process-boundaries"></a>

- [Network boundaries](build/network.md) separates repository acquisition and Bazel
  infrastructure transport from network-blocked firmware subprocesses.

## Projects And Compilation Inputs

A project declares its source graph and configuration resources. Each configuration
resolves its own ordered defaults; shared Files do not create configuration
inheritance. The component interfaces determine which settings reach each unit.

<a id="sdk-and-build-configuration"></a>
<a id="cmake-project-imports"></a>
<a id="target-selection-and-machine-semantics"></a>
<a id="cmake-build-system-selection"></a>

- [Configurations and backends](build/configuration.md) covers native and imported
  projects, independent application/bootloader configurations, chip semantics and
  explicit CMake v1/v2 selection.

<a id="components-and-images"></a>
<a id="native-declarations-and-manifests"></a>
<a id="dependency-groups"></a>
<a id="ordinary-cc-libraries"></a>

- [Components and C/C++ dependencies](build/components.md) defines public/local
  interfaces, conditional dependency groups and ordinary `CcInfo` integration.

<a id="embedded-resources-and-certificates"></a>

- [Resources and certificates](build/resources.md) describes explicit binary/text
  embedding, logical names, retained symbols and generated certificate bundles.

<a id="native-cmake-producers"></a>

- [Native generators](build/generators.md) covers supported producer recipes,
  generated Files, filesystem images and errors for unsupported commands or inputs.

## Images, Security And Publication

An image owns ELF, map and BIN outputs. Checked placements bind images or data to
a native layout; packages publish explicitly selected entries and demanded native
auxiliary artifacts. Operator commands consume the prepared package separately.

<a id="images-partition-tables-and-checked-publication"></a>
<a id="ram-images"></a>
<a id="providers-and-canonical-artifacts"></a>

- [Images and publication](build/images.md) explains output groups, native tables,
  layout compatibility, placement checks, RAM images and artifact providers.

<a id="explicit-signed-artifacts"></a>
<a id="flash-encryption"></a>
<a id="independent-esp-tee"></a>

- [Signing, encryption and TEE](build/security.md) specifies verified signed
  artifacts, key boundaries, flash-encryption policy and independent secure images.

<a id="flash-package-and-operator-runtime"></a>

- [Packages and operator commands](build/flash.md) covers native publication data,
  SDK/runtime provenance, local command settings and explicit hardware invocation.

## Reuse And Validation

[Unity host tests](build/host-tests.md) use ordinary `cc_test` with optional
SDK-bound framework and main libraries. Host dependencies and test doubles are
explicit and remain separate from ESP firmware compilation and operator access.

<a id="cache-boundaries-and-validation"></a>
<a id="cache-validation"></a>
<a id="multi-chip-and-multi-sdk-analysis"></a>
<a id="distributable-rules-layout"></a>

[Reuse and variants](build/reuse.md) explains per-owner isolation, multi-chip/SDK
analysis and standalone distribution. For an unexpected rebuild, follow the
[cache reference](esp-idf-cache-audit.md); for executed SDK/backend coverage and its
limits, use the [testing guide](../testing.md). The [generated API](../BUILD.bazel)
lists rule attributes and provider fields.
