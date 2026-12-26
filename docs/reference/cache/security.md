# Security, filesystems and TEE cache scopes

[Documentation](../../README.md) · [Topic index](../esp-idf-cache-audit.md)

Commands use the module root unless a consumer workspace is explicitly specified.

## Security, Filesystem And TEE Artifacts

Signing and verification have a separate selected security runtime. Private key
Files enter their actual cryptographic actions; Configure receives the declared
logical identity/version, and V1 consumers receive the separately extracted
public key where the SDK requires it. A V2 private-key byte change therefore
does not invalidate Configure, compile, archive, link or image conversion.
Signed data binds its own payload without demanding compilation of its layout
image. Placement/package actions revalidate final bytes, SDK policy and public
evidence. ELF-only requests do not demand signatures or publication.

Integrated image/data signing preserves those action/input boundaries. A
private-key-only change
may invalidate signing, verification and their publication consumers, not raw
conversion or firmware compilation. V1 public-key changes remain genuine inputs
of the SDK configurations and units that embed them. Any signed deployment table
must be separate from the unsigned semantic layout used by configuration and
placement; its signature must not enter that layout's descriptor/hash identity or
the firmware input closure. Package checks must bind both representations and
their evidence without weakening the existing layout/size checks.

Integrated image/raw-data signing preserves one signed-data owner through typed
raw-data partition reuse. Each consuming placement validates its own geometry
without demanding the owner's placement validation. A binary output-group demand
does not request placement, package or image compilation. Separate wrapper rules
and aliases are absent. Repeating the same signing selection on distinct targets
is not a cache-sharing guarantee. Config-owned V1 deployment tables are independently
signed and verified, with unsigned layout inputs retained. See the
[public API](../esp-idf-api.md).
See the
[interface constraints](../../adr/0018-signed-artifact-boundaries.md#declaration-interfaces-and-action-boundaries).
External/HSM signing is intentionally outside the contract, rather than a reason
to add network access or disable normal action caching.

Signing variants use `esp_idf_image(base = ...)` to retain one unsigned image's
compile/archive/link/conversion owner across explicit signer selections. ELF-only
demand forwards that owner's Files. V2 append actions bind one private key each;
changing only a later signer preserves the earlier signed prefix and reaches
only later append actions, final verification and affected publication. Explicit
package trust consumes public extraction outputs, never private Files.

SPIFFS and FATFS use independently projected native publication producers.
Each producer binds its declared content Files and SDK tools. FATFS metadata
preservation additionally binds an explicit timestamp; host mtimes are not an
undeclared input. A native-publication output-group request requires no app
compilation. Changing one filesystem payload preserves unrelated producer
recipes and compiler actions, subject to existing conservative Configure inputs.

Flash-encryption packages contain checked plaintext and public per-offset policy.
Device keys, ports and output directories belong only to isolated operator
commands; none enters firmware, signatures or package action inputs. The V1
runtime-selected workflow also preserves productive paths. Existing setting-based
commands retain the Bazel output-path qualification limit explained below.
Offline encryption creates an explicit deployment directory outside build actions.

One-time V1 packages add only public bootstrap/update intent and flash hashes.
The dedicated provisioning runtime, explicit port and runtime confirmation are
operator inputs. SDK eFuse preflight and first-boot device state are never build
inputs, repository acquisition inputs or cached signature/package outputs. V1
public verification Files retain their legitimate native compilation edges.

An independent TEE config binds a forward partition-table File, its own defaults,
explicit component selections and service YAML. Its generated interface headers
are canonical configured snapshots bound only to actual consuming units.
Application and TEE bodies retain separate compile/archive/link owners; shared
interface changes reach both required consumer sets. Application service imports
can declare their interface Files separately from
secure implementation Files when their native CMake branch is interface-only.
Sharing an implementation in an exported include scope legitimately binds it to
conservative macro-include/linker fallbacks; keep those complete File unions.
Public include directories contain interface headers, keeping implementation
directories outside consumers' textual-input scopes as in the SDK TEE example.
Shared interface edits can still reach broad native SDK include scopes under
the existing conservative header bindings; they do not carry the one-unit body
edit budget. Content-equal objects/archives retain their downstream cache reuse.

Native archive member names are ordered recipe data, preserving SDK linker
placement while retaining one
action per archive and the existing module object paths. Disabled TEE symbols
do not widen ordinary layout evidence. See [Testing](../../testing.md) for executed
body/key/interface changes, input returns and disk replay; these contracts do
not establish hardware acceptance or remote-cache transport.

## Runtime V1 Selection And Bazel Output Paths

The V1 operator selects the already-built package directory and serial port at
runtime. Its SDK-local executable has no package/image dependency, so either
selection changes no artifact action or path. The native regression builds the
package, then the operator, and requires zero additional productive image,
signature, table, placement or package actions.

The existing flash/encryption adapters retain their buildsetting interface.
Clearing those settings preserves semantic input isolation, but Bazel 9's dynamic
output-directory baseline can still produce different `ST-*` paths after a
command-line setting changes, even when the cleared build options are equal.
This was observed while qualifying the operator boundary and corresponds to
[Bazel's output-path baseline issue](https://github.com/bazelbuild/bazel/issues/28989).
SDK-free provider forwarding alone does not establish cross-invocation path/cache
identity for that setting-based interface. No global naming flag, stripped path,
network opt-out, reduced input closure or uncached-action workaround is required
by the runtime-selected V1 workflow.

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)
