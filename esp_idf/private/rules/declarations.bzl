"""Declaration collection and dependency groups without execution/toolchain loads."""

load(":kconfig_conditions.bzl", "ESP_IDF_CONDITION_LIMIT", "esp_idf_kconfig_program")
load(":providers.bzl", "EspIdfDeclarationInfo", "EspIdfImportInfo")

def esp_idf_merge_declarations(destination, incoming):
    """Merge label-keyed declaration records, rejecting conflicting identities.

    Args:
        destination: Collected graph/import/manifest records, updated in place.
        incoming: Additional declarations with their original identities.
    """
    for identity, declaration in incoming.items():
        if identity in destination and destination[identity] != declaration:
            fail("Conflicting component declarations: " + identity)
        destination[identity] = declaration

def esp_idf_declaration(ctx, node):
    """Collect explicit dependency declarations without execution bindings.

    Args:
        ctx: Component or dependency-group rule context.
        node: The owner's semantic declaration fields.

    Returns:
        Declaration and default source providers for the complete candidate graph.
    """
    key = str(ctx.label)
    nodes, manifests, imports, files, deps, local_deps = {}, {}, {}, [], [], []
    for target in ctx.attr.deps + getattr(ctx.attr, "local_deps", []):
        destination = deps if target in ctx.attr.deps else local_deps
        if EspIdfImportInfo in target:
            imports[str(target.label)] = target[EspIdfImportInfo]
            destination.append("sdk:" + target[EspIdfImportInfo].name)
        elif EspIdfDeclarationInfo in target:
            info = target[EspIdfDeclarationInfo]
            esp_idf_merge_declarations(nodes, info.nodes)
            bound_manifests = {}
            for label, manifest in info.manifests.items():
                bound_manifests[label] = dict(manifest, name = node["name"], owner = key) if node["type"] == "component" and not manifest.get("owner") else manifest
            esp_idf_merge_declarations(manifests, bound_manifests)
            esp_idf_merge_declarations(imports, info.imports)
            files.append(info.files)
            destination.extend(info.roots)
        else:
            fail("Expected a native component/resource, CMake import or static CcInfo dependency: " + str(target.label))
    node["deps"] = deps
    if local_deps:
        node["local_deps"] = local_deps
    nodes[key] = node
    own_files = getattr(ctx.files, "srcs", []) + getattr(ctx.files, "hdrs", [])
    for field in ["linker_fragments", "kconfigs", "project_kconfigs", "kconfig_inputs"]:
        own_files += getattr(ctx.files, field, [])
    declared = depset(own_files, transitive = files)
    return [EspIdfDeclarationInfo(roots = [key], nodes = nodes, files = declared, manifests = manifests, imports = imports), DefaultInfo(files = declared)]

def _esp_idf_dependency_group_impl(ctx):
    conditions = [esp_idf_kconfig_program(condition) for condition in ctx.attr.kconfig_conditions]
    size = 0
    for condition in conditions:
        size += len(condition["program"])
    if size > ESP_IDF_CONDITION_LIMIT:
        fail("A dependency group's Kconfig conditions exceed " + str(ESP_IDF_CONDITION_LIMIT) + " instructions")
    node = dict(type = "dependency_group")
    if conditions:
        node["kconfig_conditions"] = conditions
    return esp_idf_declaration(ctx, node)

def esp_idf_dependency_group_rule(dependency_aspects = []):
    """Construct a declaration-only group, optionally adapting ordinary CcInfo.

    SDK facades contain only SDK descriptors and load no C/C++ or Python rules.
    Public groups attach the same source aspect as native components.

    Args:
        dependency_aspects: Source collection aspects for public dependencies.

    Returns:
        A declaration-only rule with dependencies and optional Kconfig conditions.
    """
    return rule(
        implementation = _esp_idf_dependency_group_impl,
        doc = "Group dependencies without compilation or an archive. Consumers choose deps or local_deps visibility.",
        attrs = {
            "deps": attr.label_list(aspects = dependency_aspects),
            "kconfig_conditions": attr.string_list(doc = "Conditions built with esp_idf_kconfig; all must match resolved Kconfig. Empty means unconditional. Evaluation happens during execution, never target analysis."),
        },
    )
