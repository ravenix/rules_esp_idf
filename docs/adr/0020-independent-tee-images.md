# 0020: Explicit Independent ESP-TEE Images

Status: Accepted

## Context

The SDK application creates an ESP-TEE ExternalProject with inherited sdkconfig,
service headers and partition-table paths. Executing that project would hide
compilation behind a nested build and defeat per-unit caching. An independent
TEE image also needs a precise binding to the table used during configuration.

## Decision

A capable SDK exposes the source-only `//:tee` project. `esp_idf_config` explicitly
selects `tee_mode = "application"` or `"secure"`. The latter selects that SDK
subproject, its supported v1 backend, its own declared defaults, service imports,
YAML and an explicit generated `tee_partition_table` File. `tee_deps` explicitly
binds catalog/native requirements of the SDK subproject,
including its declared JSON-generator manifest. Acquisition stays in MODULE;
missing selections fail without CMake downloads. No app compilation is
required to produce that forward artifact. Configuration values are not inherited
from another config; libc/machine isolation follows each resolved native model.
A selected secure-libc choice must agree with the TEE config's own libc. Custom
services use exact declared component aliases, never parent-directory discovery.
These explicit service names are selected executable roots when the native SDK
links their archives; registration of other manual imports still grants only
availability. A service implementation therefore survives graph projection even
when its references originate in the generated service table.
An application-facing service import declares only its CMake/interface/YAML
Files when the native CMake branch has no application implementation. The secure
configuration uses a separate import with the same component name and its actual
implementation Files. Explicitly sharing implementation Files also exposes them
as potential textual inputs in exported include scopes; existing conservative
compiler/linker fallbacks remain complete and can invalidate on those bytes.
Public include directories follow the SDK example's header-only `include/`
layout; exporting an implementation directory exposes its bodies to consuming
units' conservative textual-input scopes in either configuration.
Imported projects receive each selected manual/managed component through its
exact alias. In a TEE configuration, the native requirement property lists are
passed to the selected SDK Component Manager namespace/local-precedence resolver
and replaced with its result. Registry names and CMake short names therefore
follow SDK semantics without custom alias guesses or source mutations.

For an explicitly bound application only, the exact SDK TEE ExternalProject
source is replaced by a metadata target. Unsupported source/argument contracts
fail. Other external projects gain no execution capability. The resulting native
TEE flash registration is an executable binding, never an ordinary data producer.
No nested CMake build, Ninja invocation or generated target label is introduced.

The SDK's literal `python` command resolves through an operation-local alias of
the already selected worker interpreter, with its complete declared package paths.
CMake's native process semantics stay intact. Both configurations invoke the
selected SDK service parser over declared SDK and
custom YAML. The application exports the SDK's actual service-header directory;
no include path is guessed. Generated headers in this owned directory become
explicit configured snapshots. They are the only additional accepted Configure
files; unknown generated inputs retain the existing failure behavior. Python
supplies template data; whole CMake programs remain declared Jinja templates.

TEE compile/archive/link/linker preprocessing/conversion use the existing action
pipeline under independent owners. Native TEE size checks produce a typed
`tee_partition` policy. SDK partition enums identify TEE slots; ordinary apps or
raw data cannot masquerade as TEE executables. Placement in a secondary TEE
slot also preserves the SDK's size bound from its primary reference subtype;
both the native reference and the actual destination must fit. Cross-configuration validation
checks the actual native size-check table operand, its digest and the
generated service-interface digest shared with the app. Packages have explicit
membership; signed TEE images reuse the SDK security rules and encryption policy.
Standalone signed images are OTA payloads without initial OTA-data demands.

## Cache And Validation

A TEE implementation body change must compile only its affected TEE unit; an app
body change must not rebuild TEE or bootloader. Shared service interfaces are
explicit inputs of both configurations, and required native consumers rebuild.
Configured snapshots and projected recipes preserve ordinary per-unit cache keys.
The one-unit body-edit budget does not apply to a shared public interface:
native SDK include scopes and existing conservative header bindings can fan out
widely. Equal compiler outputs still permit archive/link/conversion reuse.
Disabled TEE Kconfig symbols do not enter ordinary layout evidence; existing
non-TEE publication semantics remain unchanged.
All productive actions remain network-blocked and bind their complete SDK/runtime
and original Files. There is no shared writable SDK or private cache.

The real-SDK test declares independent app, custom service, TEE and bootloader,
typed publication, body edits/returns and disk replay. The tee_basic migration
uses original selected SDK sources. Secure OTA uses the same signed image API;
network services and credentials remain consumer inputs. See `docs/testing.md`
for the distinction between declared cases, executed results and hardware limits.
