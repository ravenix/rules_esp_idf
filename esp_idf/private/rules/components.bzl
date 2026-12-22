"""Native component and ordinary C/C++ declarations."""

load("@rules_cc//cc/common:cc_info.bzl", "CcInfo")
load(":component_inputs.bzl", "esp_idf_component_includes", "esp_idf_is_translation_unit")
load(":declarations.bzl", "esp_idf_dependency_group_rule", _esp_idf_declaration = "esp_idf_declaration")
load(":providers.bzl", "EspIdfDeclarationInfo")

def _esp_idf_cc_declaration_impl(target, ctx):
    if CcInfo not in target:
        return []
    key = str(target.label)
    context = target[CcInfo].compilation_context
    own_sources = getattr(ctx.rule.files, "srcs", [])
    supported = ctx.rule.kind == "cc_library"
    nodes, files = {}, [context.headers]
    for dep in getattr(ctx.rule.attr, "deps", []):
        if EspIdfDeclarationInfo in dep:
            item = dep[EspIdfDeclarationInfo]
            nodes.update(item.nodes)
            files.append(item.files)
    dependencies = [str(dep.label) for dep in getattr(ctx.rule.attr, "deps", []) if EspIdfDeclarationInfo in dep]
    libraries, flags = [], []
    link_inputs = list(getattr(ctx.rule.files, "additional_linker_inputs", [])) if supported else []
    if not supported:
        for item in target[CcInfo].linking_context.linker_inputs.to_list():
            if item.linkstamps:
                fail("ESP image does not support linkstamps: " + key)
            flags += item.user_link_flags
            for library in item.libraries:
                if library.lto_bitcode_files or library.pic_lto_bitcode_files:
                    fail("ESP image does not support LTO inputs: " + key)
                archive = library.static_library or library.pic_static_library
                if not archive:
                    fail("ESP image requires static CcInfo dependencies: " + key)
                libraries.append(dict(path = archive.path, alwayslink = library.alwayslink))
                files.append(depset([archive]))
            link_inputs += item.additional_inputs
    files.append(depset(link_inputs))
    node = dict(link_inputs = [file.path for file in link_inputs], textual_inputs = [file.path for file in own_sources if not esp_idf_is_translation_unit(file)], type = "cc", name = key, deps = dependencies, srcs = [file.path for file in own_sources if esp_idf_is_translation_unit(file)] if supported else [], includes = context.includes.to_list(), quote_includes = context.quote_includes.to_list(), system_includes = context.system_includes.to_list(), hdrs = [file.path for file in context.headers.to_list()], defines = context.defines.to_list(), local_defines = context.local_defines.to_list(), compilation_mode = ctx.var.get("COMPILATION_MODE", "fastbuild"), copts = getattr(ctx.rule.attr, "copts", []) if supported else [], archives = libraries, linkopts = flags + (getattr(ctx.rule.attr, "linkopts", []) if supported else []), alwayslink = getattr(ctx.rule.attr, "alwayslink", False))
    nodes[key] = node
    return [EspIdfDeclarationInfo(roots = [key], nodes = nodes, files = depset(own_sources, transitive = files), manifests = {}, imports = {})]

esp_idf_cc_declaration = aspect(implementation = _esp_idf_cc_declaration_impl, attr_aspects = ["deps"])

def _esp_idf_component_impl(ctx):
    own_files = ctx.files.srcs + ctx.files.hdrs
    node = dict(type = "component", name = ctx.attr.component_name or ctx.label.name, srcs = [file.path for file in ctx.files.srcs if esp_idf_is_translation_unit(file)], textual_inputs = [file.path for file in ctx.files.srcs if not esp_idf_is_translation_unit(file)], hdrs = [file.path for file in ctx.files.hdrs], includes = esp_idf_component_includes(ctx.label, own_files, ctx.attr.includes, "includes"), defines = ctx.attr.defines, copts = ctx.attr.copts, cxx_standard = ctx.attr.cxx_standard, kconfigs = ctx.files.kconfigs, project_kconfigs = ctx.files.project_kconfigs, kconfig_inputs = ctx.files.kconfig_inputs)
    for field in ["local_defines", "linker_fragments", "alwayslink"]:
        value = [file.path for file in ctx.files.linker_fragments] if field == "linker_fragments" else getattr(ctx.attr, field)
        if value:
            node[field] = value
    if ctx.attr.local_includes:
        node["local_includes"] = esp_idf_component_includes(ctx.label, own_files, ctx.attr.local_includes, "local_includes")
    return _esp_idf_declaration(ctx, node)

esp_idf_component = rule(implementation = _esp_idf_component_impl, attrs = {
    "srcs": attr.label_list(allow_files = True, doc = "Translation units and local textual/additional input Files."),
    "hdrs": attr.label_list(allow_files = True, doc = "Public Files; does not export their parent directories."),
    "deps": attr.label_list(aspects = [esp_idf_cc_declaration]),
    "includes": attr.string_list(doc = "Public logical include directories, projected through own declared Files."),
    "defines": attr.string_list(),
    "copts": attr.string_list(),
    "cxx_standard": attr.int(),
    "kconfigs": attr.label_list(allow_files = True, doc = "Component-menu Kconfig root Files."),
    "project_kconfigs": attr.label_list(allow_files = True, doc = "Top-level project Kconfig root Files."),
    "kconfig_inputs": attr.label_list(allow_files = True, doc = "Additional declared Kconfig inputs, never automatically sourced roots."),
    "component_name": attr.string(),
    "local_deps": attr.label_list(aspects = [esp_idf_cc_declaration], doc = "Compile/link dependencies excluded from the exported interface."),
    "local_includes": attr.string_list(doc = "Logical include directories projected like includes, used only by this component."),
    "local_defines": attr.string_list(doc = "Definitions visible only while compiling this component."),
    "linker_fragments": attr.label_list(allow_files = True, doc = "Declared ldgen fragments, consumed only by linking."),
    "alwayslink": attr.bool(doc = "Retain all component archive members during linking."),
})

esp_idf_dependency_group = esp_idf_dependency_group_rule([esp_idf_cc_declaration])
