# Setup and SDK ownership

[Documentation](../../README.md) · [Topic index](../esp-idf-build.md)

Commands use the module root unless a consumer workspace is explicitly specified.

`rules_esp_idf` builds standalone ESP-IDF images with BUILD-owned CMake configuration,
explicit source/runtime provisioning and separate artifact actions and publication targets. The
[ADRs](../../adr/README.md) explain decisions; the [cache reference](../esp-idf-cache-audit.md)
defines invalidation units. Commands run from this module root unless a consumer
workspace is specified. The technical minimum is Bazel 9.0.2. Development uses Bazel 9.3.1; CI targets both versions, including nested Bazel builds.
Python provisioning requires rules_python 2.5.0 or newer through Bazel Central
Registry. `bazel_dep(name = "rules_python", version = "2.5.0")` selects the
reviewed registry release, including its MODULE version patch. SDK-owned Python
resolution remains separate from this module dependency. See the
[minimal MODULE](../../../examples/minimal/MODULE.bazel) for consumer setup.

## Build Entry And Prerequisites

Bazel 9.0.2 is the supported minimum. Its repository-contents cache keys include
host OS and CPU, and it contains the interpreter-symlink relocation fix from
9.0.1. These corrections preserve reuse across output bases and host isolation
without disabling repository caching. The action-template API exists in 9.0.0.
The compatibility regression builds with a fresh contents cache, removes the
original output base and builds in a second output base using that cache.
See the [9.0.1](https://github.com/bazelbuild/bazel/releases/tag/9.0.1) and
[9.0.2 release notes](https://github.com/bazelbuild/bazel/releases/tag/9.0.2).

On a supported host with Bazel, checked-out source/configuration, SDK system
prerequisites and access to declared dependency sources, build the consumer target:

```sh
bazel build //:image
```

This is also the first command with empty output/repository/action caches. Source
acquisition, SDK tools, reviewed resolver/inspection tooling, constrained Python
packages, generated libraries, CMake configuration and artifact actions are normal
dependencies. The ELF inspector's parser wheel belongs only to repository evaluation;
CMake source templates belong to declared BUILD runtime data. Neither requires a
consumer-maintained pip declaration or a separate setup command.
There is no required fetch/query/bootstrap/lock-generation/environment activation.
Inspection and refresh commands are optional maintenance tools.

Network access is needed for unavailable declared artifacts and live Python resolution
in repository evaluation. Credentials follow the acquisition tool's supported
configuration and stay out of committed examples/index URLs. Integrity mismatches
and unavailable selections fail instead of using unchecked sources or an older
resolved package set. Supported host/system libraries and Windows symlink
prerequisites remain explicit. Repository evaluation is demand-driven; the ownership
boundary does not promise a global temporal barrier within a Bazel command.

## MODULE And BUILD Ownership

MODULE owns explicit SDK sources, immutable source pins, Python snapshots and
executable capabilities. BUILD owns chip, CMake lifecycle, components/imports,
defaults, Kconfig, partition CSV and project metadata. SDK selection has no global
active instance or replaceable module default:

```starlark
idf = use_extension("@rules_esp_idf//esp_idf:extensions.bzl", "esp_idf")
idf.sdk(name = "image_sdk", version = "6.1.1")
idf.sdk(name = "other_sdk", version = "5.5")
use_repo(idf, "image_sdk", "other_sdk")
```

`idf.sdk` requires `name` and accepts `version`, `source`, `constraints`,
`execution_hosts`, `package_index`, `python_version` and `python_interpreter`. Select either
an exact catalog `version`, or paired existing SDK-root `source` Kconfig and
`constraints` labels. Conflicts, duplicate/generated repository names and absent
selections fail. The module's own SDK/Python examples are development dependencies
and do not supply implicit consumer selections.

The complete supported SDK facade is:

| Label in `@image_sdk` | Contract |
| --- | --- |
| `//:sdk` | Typed source/identity provider for BUILD and direct SDK anchor for MODULE |
| `//:constraints` | Matching constraints File, available to BUILD consumers |
| `//:bootloader` | Action-free import of this SDK's default bootloader subproject, without application CSV inputs |
| `//:tee` | Action-free import of the SDK TEE subproject when the selected SDK provides it |
| `//:components` | Contextual aggregate of SDK component declarations |
| `//components:<name>` | One SDK component declaration, such as `freertos` |
| `//testing:unity` | Optional testonly SDK Unity host library and TEST_CASE registration, without main |
| `//testing:unity_main` | Optional testonly noninteractive cc_test runner using that same Unity library |
| `//tools:flash` | Local flash executable bound to this SDK |
| `//tools:encrypted-flash` | SDK-bound operator for checked flash-encryption workflows |
| `//tools:encrypt` | SDK-bound offline encryption operator with local device-key selection |
| `//tools:provision-v1` | SDK-bound V1 bootstrap/update operator; package directory, port and bootstrap confirmation are runtime arguments |

SDK selection always uses `sdk = "@image_sdk//:sdk"`. Repository/extension
contexts cannot evaluate BUILD providers. The internal metadata adapter derives a
fixed private file label in the anchor's canonical repository, validates its
schema and SDK identity, and reads static release/source metadata and lazy runtime
labels. `use_repo` aliases work through normal repository mapping. MODULE requires
the direct SDK repository anchor; arbitrary BUILD aliases cannot be followed at
that phase. BUILD rules consume typed providers and support ordinary target aliases.
Users do not select SDKs by JSON filenames.

The [Unity host capabilities](host-tests.md) use the existing source inventory and
ordinary host C/C++ toolchain, independently of ESP image configuration and SDK
Python/execution-tool selection. Their presence does not build tests; consumers
select them explicitly through native cc_test dependencies.

One private SDK descriptor combines identity, release provenance, source anchors,
constraints and lazy runtime pointers. It contains no resolved lock, installed
runtime inventory or moving constraints contents/digest. The physical source
repository keeps its own extraction metadata; that implementation closure does
not load the facade adapter or command rules. Source facade evaluation reads no
Python installation, constraints bytes or locks and executes no CMake.

SDK component declarations derive from direct `components/<name>/CMakeLists.txt`
members of the source repository's declared inventory. Local SDK facades observe
the original SDK tree for changes and consume that inventory snapshot, rather
than enumerating directories through a generated view during repository refresh.
This keeps metadata consistent after a rejected local SDK is restored. Physical
source extraction remains outside the facade implementation's load closure.

The SDK extension also exports the already provisioned `<sdk_name>_sources`
repository. Explicitly import it for original files or complete sources:

```starlark
use_repo(idf, "image_sdk", application_sources = "image_sdk_sources")
```

| Label in `@application_sources` | Contract |
| --- | --- |
| `//:sources` | Complete original SDK source inventory |
| `//:Kconfig` | Original SDK root anchor |
| `//:components/<path>` | Original SDK component file |
| `//:tools/<path>` | Original SDK tool/configuration file |
| `//:examples/<path>` | Original example source, defaults or resource |
| `//:<other-original-path>` | Any other explicitly inventoried original file |

This is the same physical extraction, with no extra archive, view or runtime.
The SDK facade has no original-file aliases or redundant `:sources` aggregate.
Source paths containing `components` or `tools` remain in the sources repository's
root package; semantic SDK `components` and `tools` are real separate packages.

The public rules repository facade is:

| Entry point | Contract |
| --- | --- |
| `//esp_idf:extensions.bzl`, `esp_idf` | `sdk` acquisition and SDK-specific Python selection |
| `//esp_idf:component_manager.bzl`, `esp_idf_component_manager` | `from_manifest` candidate acquisition, explicitly associated with `sdk = "@image_sdk//:sdk"` |
| `//esp_idf:tools.bzl`, `esp_idf_tools` / `esp_idf_declare_toolset` | Advanced toolset selection/inspection for a direct SDK anchor |
| `//esp_idf:python_tools.bzl`, `esp_idf_python_tools` | Optional bootstrap mirror/interpreter configuration |
| `//esp_idf:defs.bzl` and individual rule files | Native declarations, configuration, imports, embed, images, partitions and packages |
| `//esp_idf:kconfig.bzl` | Typed Kconfig condition constructors |
| `//esp_idf:providers.bzl` | The fourteen public declaration/artifact providers in the [API inventory](../esp-idf-api.md#providers-and-artifact-selection) |
| `//esp_idf:repositories.bzl` | Mechanical `esp_idf_source_repository` source views |
| `//tools:package` | Command package label flag |
| `//tools:port` | Command serial-port string flag |
| `//:chip` | Advanced explicit chip setting used by image transitions |
| `//esp_idf/toolchains:execution_type` | SDK execution toolchain type for platform resolution |
| `//esp_idf/constraints:{esp_chip,esp_toolset,host_arm_abi,host_libc,macos_runtime}` | ESP-specific constraint settings |
| `//esp_idf/constraints:{linux-armel,linux-armhf,glibc_2_28,musl,macos_11,macos_older}` | ABI/runtime constraint values; OS/CPU use `@platforms` |

The public `tools.bzl` extension retains its identity and provides advanced
selection requests. It is independent of the SDK `//tools` command package.
Normal image consumers need neither that extension nor bootstrap customization.
Internal configuration settings, test targets, distribution filegroups and exported
implementation files do not extend the supported consumer API.

SDK acquisition and manifest acquisition remain separate extensions. They have
different freshness and ownership: pinned source declarations versus observed
registry/Git candidates interpreted using the selected SDK's component manager.
The explicit SDK anchor supplies SDK version, builtins and matching runtime without
duplicating version selection. The component extension consumes already declared
SDK repositories; it never reads its own extension's generated repository. Each
manifest root has its own public catalog repository, although one extension
resolution can visit several registered roots. No per-root resolver isolation is
promised. This separation permits source-only SDK use and independent manual
component provisioning without a global SDK name registry.

The SDK owns its Python snapshots and executable inventory. Its default
`execution_hosts = ["local"]` provisions the local capability; foreign hosts can be
listed explicitly. Bazel chooses the actual execution platform through its normal
registered platforms and constraints. A consumer using standard OS/CPU constraint
labels declares `platforms` directly in its MODULE:

```starlark
bazel_dep(name = "platforms", version = "1.1.0")
idf.sdk(name = "worker_sdk", version = "6.1",
        execution_hosts = ["local", "linux-arm64"])
use_repo(idf, "worker_sdk")
register_execution_platforms("//platforms:linux_arm64_worker")
```

The consumer's worker platform declares actual execution prerequisites explicitly:

```starlark
platform(
    name = "linux_arm64_worker",
    constraint_values = [
        "@platforms//os:linux",
        "@platforms//cpu:aarch64",
        "@rules_esp_idf//esp_idf/constraints:glibc_2_28",
    ],
)
```

The libc value asserts a compatible minimum; it does not inspect the worker.
Default runtime constraints preserve ordinary local-platform use, but omission is
not proof of remote-worker compatibility. musl and older macOS environments must
declare their incompatible values and cannot match these SDK toolchains.

The module automatically registers its SDK toolchains. Consumers declare no execution
extension, runtime or Python setup. `execution_hosts = []` keeps a declaration for
source-only use. Source facade queries do not initialize SDK Python. Toolchain
registration emits runtime labels without reading installations; selected host
registries can analyze several SDK capabilities. Additional SDKs do not add their
runtime Files to an existing selected action. See the [minimal example](../../../examples/minimal/MODULE.bazel).

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)

### Specific related detail

- [SDK selection decision](../../adr/0007-release-and-tool-selection.md)
- [Repository/Python identity](../cache/repositories.md)
- [First-build checks](../../testing/repositories.md)
