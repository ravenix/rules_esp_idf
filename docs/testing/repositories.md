# First builds and Python provisioning

[Documentation](../README.md) · [Topic index](../testing.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## First-Build And Manifest Contracts

The public build-configuration initialization regression starts with
`bazel build //:configuration --@rules_esp_idf//:chip=fixture` in a fresh workspace/output base with empty declared
repository and action caches. No generated lock or preparatory command is needed.
SDK-free providers and a real native Python toolchain invoke a synthetic configure
backend, which must produce model/tree artifacts. Unchanged, server-restart,
changed-default and return builds verify initialization, invalidation and reuse.
The same regression builds a derived declaration through three images in two
chip contexts: each chip configures its source and consuming config once, while same-chip images
share those configure outputs. A successful run establishes public action wiring, not real
CMake/SDK compatibility or linking.

Manifest tests exercise configuration-independent raw candidate discovery and the
SDK's production offline solver. Conditional ^1/^2 alternatives, backtracking,
inactive roots, transitive overlays, version conflicts, overrides and require:no
have distinct assertions. Poisoned registry access verifies offline behavior.
The component catalog acquires registry/Git/local candidates only from declared
roots/edges; SDK/default/Kconfig selection remains in BUILD. Neutral declarations
without catalogs leave SDK acquisition unvisited.

The managed-input fingerprint regression uses a synthetic SDK, over a thousand
files and a native Python interpreter. Its first command is a build with empty
declared caches. It checks compact extension inputs, complete runtime/metadata
watches, source-body reuse, membership changes and server restart behavior.

```sh
bazel test //tests/unit:esp_idf_component_catalog_test //tests/unit:esp_idf_managed_components_test //tests/unit:esp_idf_managed_inputs_test //tests/repositories:esp_idf_managed_manifest_analysis_test //tests/repositories:esp_idf_managed_inputs_test
```

Upstream series constraints are moving resources. Their local repository records
observed bytes/digest without a fixed catalog integrity; a new server refreshes
selected constraints before resolution. Controlled fixtures must change the served
bytes and verify snapshot propagation, fatal unavailability and independent SDK
extraction specifications. SDK/tool archives remain hash-pinned and mismatches fail.

## Python Provisioning Checks

Direct units cover SDK composition, catalog-derived static host bindings, explicit
SDK versions/pairs, bridge canonicalization and rejection, runtime guards and
public-API contracts. Structure checks compare catalog Python versions with static
MODULE toolchain declarations/host imports, runtime test versions and suite
membership. Python 3.12 remains a bootstrap requirement independently of catalog
entries. Production and API extraction share the SDK schema. Buildifier and static
declaration checks complement these units.
Neither static parsing nor fixture definitions establish Bazel analysis or
executed provisioning/cache behavior.

For a unit-only validation, use already available Python 3.10 and 3.12 interpreters
with the reviewed `packaging==25.0` test dependency. Use explicit executable and
package import-root paths when these are supplied by an existing rules_python
installation. The commands below do not acquire packages, invoke Bazel or build
an SDK:

```sh
python3.10 -B -m unittest tests.unit.runtime_test tests.unit.sdk_contract_test tests.unit.structure_test
python3.12 -B -m unittest tests.unit.runtime_test tests.unit.sdk_contract_test tests.unit.structure_test
```

The Bazel unit suite is a separate scope: some unit targets depend on
`@esp_idf_runtime//:flash` and can trigger real SDK Python provisioning. Repository
tests invoke nested Bazel commands even when their SDK descriptions are tiny.
Run them separately when provisioning/restart/cache execution is in scope. The
query-only release suite also specifies actual local SDK version selection,
explicit failure for unmapped local series, statically bound version overrides
and direct SDK binding overrides. Its poisoned interpreter label verifies
that reading selection metadata must not execute Python; these fixture definitions
need separate execution too:

```sh
bazel test //tests/unit:esp_idf_sdk_contract_test //tests/unit:esp_idf_runtime_test //tests/unit:esp_idf_bindings_test //tests/unit:esp_idf_structure_test //tests/unit:esp_idf_host_tools_test //tests/repositories:esp_idf_python_repositories_test //tests/repositories:esp_idf_python_indexes_test
bazel build @esp_idf_runtime//:action_tools
```

The Linux repository regression uses tiny `legacy` and `current` SDK descriptions,
Python 3.10/3.12, distinct packaging pins, an explicit legacy Jinja2 constraint,
a future sdist and a same-host worker. Package expectations are fixture data,
independent of interpreter-version conditionals. The consumer's unversioned test
retains its 3.10 default while the current SDK uses 3.12; a separate legacy test
selects 3.10 against an incoming 3.12 Python setting. This preserves explicit
selection in both directions without a third interpreter. The regression
counts real uv invocations: accessing one SDK resolves only that SDK; accessing a
worker also visits its matching import base; unchanged commands on one server
reuse their result. An unused SDK has invalid requirements and an incompatible
checker and must remain unvisited. A failed SDK must not block its sibling.

It checks live restart refresh under `--lockfile_mode=error`, direct runtime
access, stable snapshot/package materialization, same-command pin updates,
backend-only sdist invalidation and failure after a transitive requirements edit.
The local entry explicitly refreshes before cacheable runtime validation, including
query-only descriptor access. This regression disables contents caching because
it deliberately edits a backend in its private output base. A second output base
must produce equal locks and package BUILD contents. These identity checks do not
measure source-wheel reproducibility, remote cache hits or wall-clock speedups.

The local Simple API regression serves deterministic tiny wheels, including the
declared packaging test dependency, Jinja2/MarkupSafe resolver fixtures and separate
non-executed native-tagged fixtures for x86_64/aarch64 worker selection. It
checks SDK index propagation through uv and pip reports, poisoned host index
variables, valid-lock refresh, index/version switching and unavailable selected
versus unused indexes. Bazel downloads only artifacts with SHA-256; no downloader
rewrite is required for hash-bound loopback HTTP fixtures. Both regressions use the
actual SDK-owned pipeline without consumer package/runtime forwarding files.
The multi-interpreter regression also executes a same-host worker runtime containing
the SDK-locked future source build. The foreign-worker SDK analysis exercises real
esptool source-wheel provisioning alongside worker-specific native wheels. Unit
checks reject platform-bound source-wheel filenames, metadata and native-library
payloads, and cover stable binary/backend/source projections and complete runtime
inputs. A unit-only result makes no native SDK, repository replay, action-cache,
remote worker, Windows execution or hardware acceptance claim.

The temporary rules copy omits the development-only SDK declarations; only Python/tool/package
distributions need network access. Nested workspaces/output bases are removed by
the test. The action-tools build checks the real SDK Python graph without image
compilation. Additional SDK builds require a relevant failure or an affected native
image contract.

## Related contracts

- [Architecture decisions](../adr/README.md)
- [Build reference](../reference/esp-idf-build.md)
- [Cache boundaries](../reference/esp-idf-cache-audit.md)
- [Validation and limitations](../testing.md)
