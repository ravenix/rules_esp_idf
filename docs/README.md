# rules_esp_idf Documentation

MODULE declares explicit SDK sources, compatible Python snapshots and executable
host inventories. BUILD declares application components and image configuration.
CMake interprets that declared graph in build actions; Bazel executes and caches
individual compilation, archive, link and publication stages. Operator commands
consume checked packages through a separate local capability.

- [Architecture decisions](adr/README.md) explain ownership, phase boundaries,
  runtime selection and their rationale as one account of the current design.
- [Consumer setup](migration.md) turns an independent project's sources and
  requirements into public MODULE/BUILD declarations.
- [Build reference](reference/esp-idf-build.md) specifies public registration,
  configuration, component and artifact contracts.
- [Cache reference](reference/esp-idf-cache-audit.md) specifies physical repository
  identities, stable projections, per-action invalidation and evidence limits.
- [Repository structure](reference/repository-structure.md) identifies public and
  private implementation responsibilities.
- [Testing](testing.md) defines executed validation suites and their limits.
- [Independent ESP-IDF examples](../examples/esp-idf/README.md) provide nine complete
  consumer projects using the selected SDK's original sources.

Generate API documentation with `bazel build //docs:esp_idf_api`. Source setup,
building, cache validation and hardware acceptance have separate responsibilities;
a generated reference or an analyzed graph is not an executed build/cache result.
