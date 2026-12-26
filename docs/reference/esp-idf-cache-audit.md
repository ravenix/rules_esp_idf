# ESP-IDF Cache Boundaries And Verification

Reusing an SDK download, a materialized repository and a compiled object involves
different inputs and identities. Investigate repeated work at the layer that
actually ran, then follow its declared inputs. Equal output bytes or a configured
graph alone do not establish an action-cache hit.

[Documentation](../README.md) · [Build reference](esp-idf-build.md)

## Acquisition And Materialization

<a id="scope"></a>
<a id="configuration-and-publication-boundaries"></a>
<a id="cache-layers"></a>

- [Cache layers](cache/layers.md) distinguishes downloads, repository contents,
  configuration and action results. It also explains independent project/layout
  ownership and where publication enters the graph.

<a id="independent-project-source-reuse"></a>
<a id="manifest-source-catalogs-and-offline-selection"></a>
<a id="tool-provenance-and-physical-repositories"></a>
<a id="sdk-owned-live-python-and-backends"></a>

- [Repository and runtime identities](cache/repositories.md) covers physical
  SDK/tool extraction, source catalogs, compatibility inspection and live Python
  resolution. Use it when acquisition or runtime preparation repeats despite
  unchanged firmware inputs.

## Build Action Reuse

Configuration, planning, generators and individual compiler/archive actions have
their own input boundaries. A change can repeat one stage while stable projected
recipes and equal downstream inputs retain reuse elsewhere.

<a id="image-action-identity-and-sharing"></a>
<a id="native-file-and-include-projection"></a>
<a id="configuration-and-input-boundaries"></a>

- [Action identities and compiler inputs](cache/actions.md) follows source bodies,
  interfaces, include scopes, configuration support and complete tool/runtime
  bindings into per-unit actions. It states the limits of cross-owner sharing.

<a id="native-generator-projections"></a>

- [Generator and publication reuse](cache/generators.md) explains connected native
  producer closures, demand projections and package/operator normalization.

<a id="security-filesystem-and-tee-artifacts"></a>

- [Security, filesystem and TEE scopes](cache/security.md) describes the effects of
  signing-key, payload, implementation and shared-interface edits, including the
  separate operator input boundary.

## Verify A Reuse Claim

<a id="determinism-isolation-and-remaining-costs"></a>
<a id="verification-method"></a>

[Verification and remaining costs](cache/verification.md) defines the observations
needed to support a cache claim: complete raw inputs and arguments, actual
execution/cache runners, edit/return/replay cases and output hashes. It separates
local evidence from remote-worker or hardware acceptance. The [testing guide](../testing.md)
provides runnable checks and records the executed matrix; the
[cache decisions](../adr/README.md#machine-workers-and-python) explain why the
boundaries exist.
