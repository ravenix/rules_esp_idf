# ADR 0009: SDK-Derived Machine Semantics

## Status

Accepted. BUILD selects image chips; SDK metadata and inspected tools determine
machine behavior without a rules-owned chip whitelist.

All native ESP chips compatible with the explicitly selected SDK are supported
equally by the same public rules and architecture/cache contracts. A test or
example selecting one chip does not establish a preferred target or restrict
support to that chip. Optional peripherals, signing modes and secondary-core
workflows follow the SDK's actual capabilities and the implemented feature
contract; equal support does not invent hardware features or missing adapters.

## Target Authority

Every `esp_idf_image` declares its chip. Its incoming transition sets the BUILD
chip setting before its build configuration, bases and components are analyzed,
so the SDK facade selects matching toolsets. Configurations read that explicit
setting; direct configuration builds require the chip flag.
One SDK source/runtime registration can serve multiple chips/configurations.
Defaults must resolve to the requested SDK target; missing support or disagreement
fails instead of choosing a default chip or an ambient toolchain.

The SDK must supply a chip CMake toolchain and SoC directory. Read executable prefix,
CPU architecture and supported-target information from actual SDK metadata. Distinguish
primary GCC from ULP tools and executable prefix from distribution name. Supported
RISC-V/Xtensa formats need no new hardcoded chip entries. Unsupported toolchain
formats, ambiguous compilers and non-ESP placeholder targets fail.

The extension declares candidate chip/host bindings from this source metadata, but
never configures them. A configured SDK provider selects its chip's tools lazily;
unused chip CMake/default combinations do not run. The configuration action discovers
actual machine/ABI/C-dialect/libc values. Its opaque output cannot transition later
native cc_library actions; direct backend compilation consumes these values instead.

## Physical Distribution And Machine Settings

Automatic SDK tool requests converge on one shared archive materialization authority.
Full SHA-256, executable host and role/layout determine physical identity, independent
of SDK name or build configuration. Check shortened names against full specifications;
adding another contract must not rename existing values. Never mirror compilers in
SDK repositories.

Distribution repositories expose complete compiler/sysroot Files, executable prefixes,
builtin include version and low-level toolchain data without CMake models. Payload
inspection and semantic compatibility/platform bindings are separate. Image SDK
providers require equal complete target contracts across declared executable hosts;
nominal version equality alone is insufficient. Physical executable/tool inputs remain
host-specific even when target compatibility matches.

The BUILD backend applies CMake-derived target flags, C dialect and libc to native
and bridged ordinary sources. Different effective machine settings/models remain
isolated. Prebuilt static inputs must match that ABI. Source-based ordinary libraries
are not linked from their host analysis archives, and matching SDK instances do not
promise shared ordinary object cache entries. Runtime preparation normalization is
separate from source compilation.

Recognize newlib/Picolibc include layouts and compiler specs as real inputs. Preserve
execroot-relative GCC system-header paths with `-fno-canonical-system-headers` and
`-no-canonical-prefixes`; sandbox symlinks must not create undeclared absolute
extraction paths. Prefix maps, redacted macros and stable member identities support
reproducibility without exempting headers or ABI payload from input tracking.
Compiler capabilities, not SDK version guesses, determine supported flags.

## Isolation And Return Stability

SDK names, declaration order and unrelated chip registrations do not identify
physical archives or compatibility values. Adding another SDK/chip can repeat
extension/analysis work but must not re-extract unchanged selected archives.
Image action outputs remain owned by their image/configuration labels.

Chip/libc/flags changes can rebuild all units whose effective contracts change. Returning to original inputs
can reuse the corresponding action outputs when definitions, paths, full tools/runtime
and cache contents still match. This is not a guarantee of shared per-object actions,
cross-worker action keys or binary equality based solely on normalized payloads.
Complete input inventories and watches remain mandatory; hidden compiler/Ninja
caches and tool pruning are not introduced.

## Validation And Limits

Check SDK-derived prefixes/architectures, multiple executable prefixes, missing SoC/
toolchain inputs, full contract mismatches, ordinary source flags and generated headers.
Inspect physical archive stamps separately from image actions. Multi-chip consumers
span RISC-V/Xtensa, application/bootloader, image/check/package and flash analysis.
Test declaration order, independent SDKs, chip/libc round trips and additional low-level
compatibility values without assuming compile sharing.

Source selection, successful graph analysis, actual compilation/linking, executed
cache reuse, byte reproducibility and hardware behavior remain separate levels.
Validation selects representative architecture/backend combinations and changed
behavior; it does not require an exhaustive per-chip matrix or define a support
whitelist. Reports identify the exact SDK/chip/lifecycle/worker actually executed.
SDK preview status remains explicit, and host builds do not certify hardware
acceptance. A downloadable toolset alone is not evidence of an executed build.
