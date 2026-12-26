# Determinism and evidence limits

[Documentation](../../README.md) · [Topic index](../esp-idf-cache-audit.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Determinism, Isolation And Remaining Costs

Strict environments, prefix maps, `-fno-canonical-system-headers`, redacted
compiler date/time macros, deterministic archives and generator environments
reduce unintended variation. These mechanisms alone do not prove equal image
bytes. Undeclared host reads, image-action network access and private persistent
subcaches would violate the action contract.

Operator driver code, device paths and baud rates are absent from image action
inputs. SDK/tool/runtime selection and complete inputs still apply to the package
that the driver consumes. Operator preparation can be chip-dependent without
allowing device arguments to alter image identity.

Conservative costs remain visible: full SDK/import/tool/runtime trees, inactive
indexing/planning inputs, separate object trees for each image, configuration/metadata variants,
per-action runtime/sandbox preparation and output-base-specific source-wheel specs.
Bazel uses normal action resource estimates, without rule-specific memory reservations.
Adapter code changes can invalidate all actions that declare that runtime once;
steady-state cache behavior is tested independently from that implementation change.
Mixed component/CcInfo graphs can also add analyzed variants. Narrowing any boundary requires evidence of complete reads,
provenance, source membership and independent SDK behavior; it must not silently
claim exact header discovery, cross-owner sharing or new target discovery.

Configure-owned scope indexing and separate SDK indexing contribute to initialization
cost. Native/configuration edits retain the SDK index; native indexing merges its
closed records with current declared native/support inputs. Measure cold configuration,
SDK indexing and the first plan, subsequent native edits, unchanged builds and clean
cache replay separately. Faster planning with a reusable index does not establish the
same speedup for the complete build; full tool/runtime inputs and per-action
preparation remain part of that measurement.

## Verification Method

Compare isolated snapshots with matching SDK/tool/Python provenance and explicit
image roots. Keep these evidence levels separate:

1. Download provenance and repository stamps establish materialization/restart
   behavior under selection, inspection and adapter edits.
2. Canonical model bytes establish semantic metadata equality. Configured-target
   counts describe analysis, including candidates unused by requested outputs.
3. Artifact reachability identifies required actions. Compare raw output paths,
   arguments, environment and complete declared input DAGs. An aquery key omits
   input contents and cannot establish an execution-cache hit. Bazel 9.3.1 aquery
   omits these compiler/archive templates and their execution-expanded children.
4. Normalized comparisons can explain path or semantic differences. Record every
   normalization; they do not establish raw identity or preservation of old entries.
5. Unchanged, source-edit, source-return and clean-output replay builds measure
   execution/cache behavior and image hashes. A source edit can preserve action
   definitions while changing lookup through its bytes.

The active SDK-free suite verifies provider/action boundaries, initialization,
source inventories, Python isolation and backend semantics. The real build probe
checks source-body changes leave configuration reusable, individual compiler invalidation,
optional/private dependency exclusion and clean disk-cache replay. Graph probes
report declarations and reachability; they do not perform the execution experiment.
Do not hide first-build setup or repeated edits behind undocumented warmups.

A replay must show positive disk-cache hits and byte-identical restored image.
Account for every local process in the unslimmed trace; allowed launcher
preparation is reported separately. A local disk-cache result says nothing about
remote transport or execution on another worker. Release selection, source
integrity, analysis, native execution, byte reproducibility and hardware acceptance
remain separate evidence levels. [Testing](../../testing.md) records their commands
and explicit matrix limits.

Runtime tree fingerprints exclude transient Python `__pycache__` entries in both
live-directory and dangling-directory-link form. The latter can remain after a
rules_python temporary bytecode cache is removed. This exclusion preserves the
same inventory identity across cache lifetimes; ordinary runtime file contents,
executable bits, linked source directories and cycle errors remain bound.

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)
