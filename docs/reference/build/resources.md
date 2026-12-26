# Embedded resources and certificates

[Documentation](../../README.md) · [Topic index](../esp-idf-build.md)

Commands use the module root unless a consumer workspace is explicitly specified.

### Embedded Resources And Certificates

```starlark
load("@rules_esp_idf//esp_idf:defs.bzl", "esp_idf_embed", "esp_idf_component")
esp_idf_embed(name = "favicon", src = "//assets:favicon.ico", mode = "binary")
esp_idf_embed(name = "server_ca", mode = "text", src = "//assets:root.pem", logical_name = "ca_cert.pem")
esp_idf_component(name = "application", srcs = ["main.c"], local_deps = [":favicon", ":server_ca"])
```

`esp_idf_embed` accepts `src`, `mode` (`binary` or `text`, default `binary`) and
`logical_name` (default the resolved File basename). PEM Files use mode = "text".
These are context-independent declarations,
consumed through component `deps`/`local_deps` or project `deps`. Their resource-only graph
projection does not add Kconfig/manifests to Configure. Their
DefaultInfo exposes the original File, not precompiled host objects.

Logical relative names use the upstream C identifier conversion for the exported
name, `_binary_<name>_start`, `_binary_<name>_end` and `<name>_length`. TEXT appends
NUL excluded from the length; the end symbol follows it. BINARY retains all bytes.
The image creates one worker-bound `EspIdfEmbedData` action per declaration, then
normal ASM compile/archive actions using CMake-derived ASM settings. Generated
Files and empty payloads are supported; directory/multi-file expansions and
traversal names fail. Each resource target owns its archive, independently of
consuming components; migrate archive-specific linker mappings accordingly.
Repeated edges deduplicate by declaration label. Selected
resource declarations with overlapping symbol aliases fail during planning;
exclusive branches may share names. Normal archive selection and GC apply.

The SDK trust bundle follows the complete native mbedTLS producer chain, including
its native binary-data embedding command. MBEDTLS_CERTIFICATE_BUNDLE and related
Kconfig values select its data and options. Public PEM resources remain separate;
they do not alter SDK trust-bundle configuration.

Pure resource nodes/edges and separately declared payload bytes do not enter the
Configure projection. Empty resource-only local edges are omitted canonically.
Manifest inputs follow typed declarations, not filenames; embedding a YAML file
does not register it as a manifest. SDK-owned payloads also belong to its conservative SDK
inventory: editing a mutable SDK can rerun Configure. Inactive resource producers
may execute as planning inputs, while inactive units/archives are not compiled.

`linker_fragments` are explicit ldgen inputs of active components. Fragment contents
stay outside configure/compiler inputs and are interpreted within linking.
`alwayslink` retains the native archive's members with scoped linker state; ordinary
CcInfo behavior and SDK archive ordering remain unchanged. Active native fragments
and ordinary/native whole archives participate in the same SDK-derived link plan.

`kconfigs` and `project_kconfigs` are label lists for the two upstream Kconfig
root roles: component-menu and top-level project-menu definitions respectively.
Both define symbols in the same project-wide configuration. They do not establish
public/private symbol scopes. `kconfig_inputs` is a label list of
additional Files reached by source/rsource and other Kconfig input edges. These
Files are declared parser inputs, not automatically sourced roots. Filegroups and
normal generated File producers are supported. All three attributes are also
available on `esp_idf_project` with the same role and File resolution.

Explicit Files in other packages receive portable logical root bindings; no
undeclared filesystem discovery is permitted. Configurations collect the transitive
declared candidate graph, including possible conditional branches, before preliminary
Kconfig/manifest evaluation. Definitions gating their own components must already
exist. CMake v1/v2 and final native Kconfig materialization use the same roots and
roles. Harness wrappers source original files to preserve relative includes.
Every project explicitly binds the definitions required by its own config.
Equal root Files are deduplicated deterministically; contradictory component/project
roles fail. Project deps declare the complete candidate graph before configuration.

Deps may include other native declarations, SDK name descriptors, imports, manifests
and supported CcInfo targets. SDK identity is retained and checked. A generated
library is owned by its providing package, not by a protocol-specific ESP wrapper.
Keep ABI defines consistent across generated bindings, runtime and consumers.

```starlark
load("@rules_esp_idf//esp_idf:defs.bzl", "esp_idf_component", "esp_idf_dependency_group", "esp_idf_kconfig")
esp_idf_dependency_group(
    name = "optional_feature",
    kconfig_conditions = [esp_idf_kconfig.equals("FEATURE_ENABLED", True)],
    deps = [":feature"],
)
esp_idf_component(
    name = "application",
    srcs = ["main.cpp"],
    hdrs = ["application.h"],
    cxx_standard = 17,
    deps = ["@managed_components//:components", ":optional_feature", "//generated:library"],
)
```

The owning project includes `:application` in deps. Register each managed root
manifest File in MODULE; its native component name is bound in BUILD. The repository catalog
owns those Files; BUILD references retain their root context and source provenance.
Only active BUILD roots enter the offline SDK solver. Managed sources use
`@managed_components//:components` or an identity-specific reference in deps.
Source versions, active
constraints and public/private edges are checked against final CMake Kconfig values.
Convergence includes source versions, conditions and active roots, not names alone.
Unknown final symbols, dependency conflicts, cycles and nonconvergence fail.
A bootloader project declares its own component roots and imports.

Use unprefixed resolved Kconfig keys such as FEATURE_ENABLED. The public
esp_idf_kconfig namespace is available from defs.bzl or kconfig.bzl:

| Helper | Contract |
|---|---|
| equals(symbol, value) | Exact bool/int/string comparison against the resolved value; no truthiness or bool/integer coercion |
| all_of(conditions) | Every operand matches; empty list is true |
| any_of(conditions) | At least one operand matches; empty list is false |
| not_(condition) | Negation; a preliminary unknown stays unknown |

```starlark
esp_idf_dependency_group(
    name = "transport",
    deps = [":network"],
    kconfig_conditions = [
        esp_idf_kconfig.any_of([
            esp_idf_kconfig.equals("TRANSPORT_WIFI", True),
            esp_idf_kconfig.equals("TRANSPORT_ETHERNET", True),
        ]),
        esp_idf_kconfig.not_(esp_idf_kconfig.equals("RECOVERY_ONLY", True)),
    ],
)
```

Helpers return opaque canonical strings. The rule's configurable string-list
attribute validates bounded schema-1 postfix programs (4096 instructions per group)
during analysis. Preliminary selection uses three-valued logic: false AND unknown
is false, true OR unknown is true, and otherwise unknown remains unresolved. Only
true groups activate. Final selection rejects every missing symbol in a reached
group, even in a decisive OR/AND; false parents hide their unvisited descendants.
An independent active edge still selects a shared member. Candidate Kconfig roots
remain available before branch selection. False branches contribute no compiled
nodes/public interface, but their declared Files can remain action inputs. Earlier
repository acquisition or generated-File preparation is not pruned by this promise. Native `select()` works for analysis-time input
settings in deps and local_deps. Resolved Kconfig values are action results: Bazel
must finish selecting dependencies before it can execute Configure. Exporting these
values as condition labels would require analysis to read its own execution result,
creating a phase cycle. Consequently no Kconfig condition labels are exported;
`esp_idf_dependency_group` performs that selection during execution. Moving
Kconfig into repository evaluation would violate BUILD ownership, image-specific
configuration and the source/configuration cache boundary. Unknown late conditions
and cycles/missing declaration edges fail.

## Related contracts

- [Architecture decisions](../../adr/README.md)
- [Build reference](../esp-idf-build.md)
- [Cache boundaries](../esp-idf-cache-audit.md)
- [Validation and limitations](../../testing.md)

### Specific related detail

- [Native resource ownership](../../adr/0004-ordinary-cc-dependencies.md)
- [File-serving resource example](../../../examples/esp-idf/protocols/http_server/file_serving/README.md)
