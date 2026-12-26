# Migrate original ESP-IDF applications to native Bazel

Each directory below is a standalone project with its own `MODULE.bazel`, BUILD
and Bazel settings. Firmware migrations use SDK-owned runtime initialization and
build `//:package`; the Unity host example runs `bazel test //:unit_test`. Each
README explains the original SDK sources and the corresponding declarations.

| Project | Learn how to migrate |
|---|---|
| [system/unit_test](system/unit_test/README.md) | Original SDK Unity cases as host cc_test, without a firmware chip or package |
| [get-started/hello_world](get-started/hello_world/README.md) | One source and implicit `main` requirements made explicit |
| [storage/nvs/nvs_rw_value](storage/nvs/nvs_rw_value/README.md) | A local SDK requirement and the corresponding NVS data partition |
| [cxx/exceptions](cxx/exceptions/README.md) | C++ sources with their original exception-runtime configuration |
| [wifi/getting_started/station](wifi/getting_started/station/README.md) | Project Kconfig and a component manifest |
| [protocols/http_server/file_serving](protocols/http_server/file_serving/README.md) | Separate BINARY resources, a native shared component and SPIFFS layout |
| [system/ota/native_ota_example](system/ota/native_ota_example/README.md) | A TEXT certificate, OTA payload and explicit factory/OTA placements |
| [build_system/cmake/multi_config](build_system/cmake/multi_config/README.md) | Conditional source lists and isolated configuration variants |
| [build_system/cmakev2/features/conditional_component](build_system/cmakev2/features/conditional_component/README.md) | Explicit CMake v2 operations and inactive component exclusion |
| [build_system/cmake/plugins](build_system/cmake/plugins/README.md) | Whole-archive retention and linker-fragment registration |

## Select the sources once

The firmware projects in the table explicitly select SDK 6.1, ESP32-C6 and
CMake v2 for application configuration. Bootloader configurations select their
backend independently. Feature examples below declare their own selections.
These firmware projects import the SDK
extension's existing source repository under a readable project-local alias:

```starlark
use_repo(idf, "example_sdk", esp_idf_example_sources = "example_sdk_sources")
```

This is the same provisioned SDK tree, with original source/default/Kconfig/resource
Files. There is no second source archive, local path discovery or source copy.
Its reviewed SDK archive integrity supplies provenance. Ordinary consumers need
not import this alias and get no additional provisioning or image inputs.
For an unrelated application repository, an independent pinned `http_archive` is
also supported; see [source acquisition](../../docs/migration.md#acquire-original-application-sources).

## Understand the common build boundary

The applications and example components use native declarations; their original
CMake entry points are explanatory references. SDK CMake still provides SDK
metadata. The standard SDK bootloader retains its original project entry and is
built as a separate image. Partition targets assign payloads to named table
entries and enforce bounds; packages contain no operator-specific settings.

`deps` exports a public compile interface. `local_deps` consumes an interface only
for its owner; `local_includes` and `local_defines` remain
local too. Both dependency kinds retain their transitive link requirements.
Resources are ordinary dependency targets, generated with SDK ASM settings by the
owning image.

Normal build targets participate in wildcard builds from their own projects. Their
`.bazelrc` explicitly sets the fixed chip for direct configuration targets. The
operator `flash` entry stays manual. Root maintenance selects named test suites;
root-wide patterns must exclude these independent projects, for example
`bazel build -- //... -//examples/...` (other fixture exclusions may also apply).

Download, repository-contents and action caches have separate identities. Sharing
SDK sources avoids duplicate provisioning within a project, not every cache miss
across independent roots. Editing a mutable SDK tree can rerun Configure because
its complete inventory is a declared input. Runtime/implementation changes can
invalidate many actions. See [cache boundaries](../../docs/reference/esp-idf-cache-audit.md)
and [validation scope](../../docs/testing/examples.md#independent-migration-projects).

Native declarations separate public `hdrs` from internal headers/additional Files
in `srcs`. Only supported C/C++/assembly extensions compile independently.
`includes` and `local_includes` declare ordered logical directories, not Files.
For external or generated headers under `include`, `includes = ["include"]`
suffices: the rule projects actual execution paths internally from declared Files.
Ambiguous directory matches fail; header membership alone exports no parent path.

Additional independent feature examples:

- [SPIFFS, raw FATFS and wear-levelling FATFS images](storage/filesystem_images/README.md)
- [Signed app/bootloader/data artifacts and encryption flows](security/signed_artifacts/README.md)
- [Independent ESP-TEE and shared secure services](security/tee/tee_basic/README.md)
- [Separate signed app and TEE OTA payloads](security/tee/tee_secure_ota/README.md)
