# ADR 0012: SDK-Owned Local Commands

## Status

Accepted. Each SDK provides independently bound commands in its `tools` package.
Flash consumes one prepared package and one serial port and verifies SDK identity,
release and Python snapshot before preparing the executable.

## Public Command And SDK Boundary

```sh
bazel run @esp_idf//tools:flash \
  --@rules_esp_idf//tools:package=//app:package \
  --@rules_esp_idf//tools:port=/dev/ttyUSB0
```

The executable label selects the SDK directly. The package label flag forwards
real providers, preserving repository mapping, aliases, visibility and testonly
semantics. The nonempty port is a string build setting. Packages intended as
public command entry points should use ordinary public visibility. Consumers
declare no flash BUILD rule or public Python runtime.

The SDK's `:sdk` target carries sources and identity without executable edges.
`//tools:flash` binds that source target and exactly its SDK-owned local runtime.
Its implementation checks the source SDK and runtime release and compares package
SDK identity, release and snapshot. A source-only SDK query never initializes
Python. Commands do not discover sibling targets from user-supplied label strings.

Command implementations live in `private/commands`. Shared helpers forward runfiles,
Windows launcher companions and declared environments. Shared settings normalize
invocation inputs at artifact boundaries. Each command has its own rule, explicit
capabilities and settings; adding another command must not add dependencies to
`:sdk`, images or existing commands. No global dispatcher, SDK selector or operator
registry exists. The declaration-only execution-toolchain bridge is independent
of local commands and contains SDK anchors and host requests, with no Python locks.

## Configuration And Cache Boundaries

The package flag resolves its actual target before the incoming package transition
clears `//tools:package` and `//tools:port`. The local runtime independently clears
the same settings and image/machine/request state, uses Bazel's local host platform
with explicit ARM32 ABI variants, selects the SDK's Python version and disables
native/rules_python zip modes. Python action tools also clear invocation settings.
The chip setting remains; cross-chip preparation reuse is not promised.

Changing the port changes command configuration and launcher environment, while
firmware/package/runtime artifact paths remain normalized. Selecting another SDK
means running another executable target and must match its package. Operator code
can repeat command preparation without entering firmware actions. Shared Python
validation and build-tool changes retain their legitimate invalidation. Moving
labels and implementations can invalidate analysis/actions once; equivalent
semantics alone do not preserve upgrade cache keys. Hardware effects are never
cached build actions.

## Executable Behavior

The command symlinks its SDK executable and writes an internal binding containing
manifest runfile, lock runfile and Python version. RunEnvironmentInfo freezes the
binding and port; inherited environment cannot replace them. Windows preserves the
.exe launcher and its adjacent un-extensioned bootstrap. rules_python owns Python
and runfiles startup.

The process accepts no program arguments. It rejects arguments or a missing port
before resolving runfiles, validating the complete snapshot or importing esptool.
It resolves every image before device access in directory/manifest runfiles,
preserves reset/stub/flash settings and writes all package artifacts, including
native OTA initialization. Building the executable prepares dependencies; running
it accesses hardware and requires explicit authorization.

## Validation

Unit tests cover generated SDK command binding, SDK metadata identity/schema,
wrong SDKs, release/snapshot mismatches, selected-only runfiles, Windows companions,
frozen environment and pre-device failures. SDK-free analysis fixtures compare
direct and flag-selected package/runtime paths and exercise provider forwarding.
Unit/static results do not establish executed Bazel transitions, build/cache replay,
Windows startup or hardware acceptance; these require their matching test runners.
