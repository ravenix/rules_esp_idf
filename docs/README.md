# rules_esp_idf Documentation

MODULE declares explicit SDK sources, compatible Python snapshots and executable
host inventories. BUILD declares application components and image configuration.
CMake interprets that declared graph in build actions; Bazel executes and caches
individual compilation, archive, link and publication stages. Operator commands
consume checked packages through a separate local capability.

<a id="reading-paths"></a>
<a id="complete-catalog"></a>

## Find The Right Contract

### Build An Application

Start with the consumer setup, then use the build reference for the inputs and
artifacts your project needs. The examples show those declarations in complete,
independent workspaces.

- [Consumer setup](migration.md) turns an independent project's sources and
  requirements into public MODULE/BUILD declarations.
- [Build reference](reference/esp-idf-build.md) specifies public registration,
  configuration, component and artifact contracts.
- [ESP-IDF feature support](reference/esp-idf-support.md) identifies supported,
  partial and absent integrations, their executed qualification and upstream examples.
- [Independent ESP-IDF examples](../examples/esp-idf/README.md) provide complete
  firmware consumer projects using the selected SDK's original sources.

The [example index](../examples/esp-idf/README.md) groups application, filesystem,
signing and TEE consumers by their declared configuration and artifact contracts.
The [security reference](reference/build/security.md) connects signing, encryption
and TEE declarations to their key, configuration and operator boundaries.

### Test Portable Application Logic

Use [native host tests](reference/build/host-tests.md) for portable C/C++ code
and existing SDK Unity registrations. The [standalone unit-test example](../examples/esp-idf/system/unit_test/README.md)
executes original SDK cases with optional SDK-bound Unity libraries. Framework
choice remains consumer-owned; [host validation](testing/host-unit-tests.md)
records the actual SDK/Bazel coverage, local fake behavior and firmware cache
isolation. This host path does not require hardware or provide a scheduler.

### Investigate A Build Or Validate A Change

Identify which cache layer or action repeated before comparing paths or hashes.
Choose tests for the claim being made: declared action shape, repository behavior,
native SDK execution and hardware acceptance have different evidence requirements.

- [Cache reference](reference/esp-idf-cache-audit.md) specifies physical repository
  identities, stable projections, per-action invalidation and evidence limits.
- [Testing](testing.md) defines executed validation suites and their limits.

### Maintain The Module

Use the repository map to locate an implementation owner and the ADRs to understand
its requirements, alternatives and validation limits. Then follow the relevant
build/cache contract and its test coverage.

- [Repository structure](reference/repository-structure.md) identifies public and
  private implementation responsibilities.
- [Architecture decisions](adr/README.md) explain ownership, phase boundaries,
  runtime selection and their rationale as one account of the current design.

The [authoring guide](documentation.md) covers detailed topic ownership, useful
entry pages and visual explanations selected for concrete reader needs.

## API Reference

The [public API inventory](reference/esp-idf-api.md) lists all BUILD
declarations, MODULE extensions, provider types, artifact selections and operator
commands. QEMU is not yet supported.

Generate API documentation with `bazel build //docs:esp_idf_api`. Source setup,
building, cache validation and hardware acceptance have separate responsibilities;
a generated reference or an analyzed graph is not an executed build/cache result.
