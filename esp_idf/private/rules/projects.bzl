"""Action-free native and imported project descriptions."""

load(":components.bzl", "esp_idf_cc_declaration")
load(":declarations.bzl", "esp_idf_merge_declarations")
load(":providers.bzl", "EspIdfDeclarationInfo", "EspIdfImportInfo", "EspIdfProjectInfo")

def _esp_idf_project_impl(ctx):
    root = ctx.file.cmake_lists if hasattr(ctx.file, "cmake_lists") else None
    name = ctx.attr.project_name if not root else None
    version = ctx.attr.project_version if not root else None
    if not root and (not name or any([char in name for char in ["/", "\\", ":", "\000"]]) or name in [".", ".."]):
        fail("Project requires a filename-safe project_name")
    if not root and (not version or "\000" in version):
        fail("Native project requires a nonempty project_version without NUL")
    if root and root.basename != "CMakeLists.txt":
        fail("cmake_lists must identify the project's CMakeLists.txt")
    nodes, manifests, imports, files, roots = {}, {}, {}, [], []
    for target in ctx.attr.deps:
        if EspIdfImportInfo in target:
            imported = target[EspIdfImportInfo]
            esp_idf_merge_declarations(imports, {str(target.label): imported})
            roots.append("sdk:" + imported.name)
            continue
        info = target[EspIdfDeclarationInfo]
        esp_idf_merge_declarations(nodes, info.nodes)
        esp_idf_merge_declarations(manifests, info.manifests)
        esp_idf_merge_declarations(imports, info.imports)
        roots += info.roots
        files.append(info.files)
    for target in ctx.attr.imports:
        esp_idf_merge_declarations(imports, {str(target.label): target[EspIdfImportInfo]})
    declarations = struct(nodes = nodes, manifests = manifests, imports = imports, roots = roots, files = depset(transitive = files))
    imported_files = depset(([root] if root else []) + (ctx.files.srcs if hasattr(ctx.files, "srcs") else []))
    project = EspIdfProjectInfo(
        label = ctx.label,
        project_name = name,
        project_version = version,
        project_scope = ctx.attr.project_scope,
        directory = ctx.label.package,
        declarations = declarations,
        imports = imports,
        cmake_inputs = ctx.attr.cmake_inputs,
        kconfig_roots = [struct(file = file, role = role) for field, role in [("kconfigs", "component"), ("project_kconfigs", "project")] for file in getattr(ctx.files, field)],
        kconfig_inputs = ctx.files.kconfig_inputs,
        root = root,
        files = imported_files,
        cmake_target = ctx.attr.cmake_target if root else "",
    )
    return [project, DefaultInfo(files = depset(transitive = [declarations.files, project.files] + [item.files for item in imports.values()]))]

def _esp_idf_project_attrs():
    return {
        "project_scope": attr.string(),
        "deps": attr.label_list(providers = [[EspIdfDeclarationInfo], [EspIdfImportInfo]], aspects = [esp_idf_cc_declaration]),
        "imports": attr.label_list(providers = [EspIdfImportInfo]),
        "cmake_inputs": attr.label_list(allow_files = True),
        "kconfigs": attr.label_list(allow_files = True),
        "project_kconfigs": attr.label_list(allow_files = True),
        "kconfig_inputs": attr.label_list(allow_files = True),
    }

esp_idf_project = rule(
    implementation = _esp_idf_project_impl,
    attrs = dict(_esp_idf_project_attrs(), project_name = attr.string(mandatory = True), project_version = attr.string(mandatory = True)),
)

esp_idf_import_project = rule(
    implementation = _esp_idf_project_impl,
    attrs = dict(_esp_idf_project_attrs(), cmake_lists = attr.label(mandatory = True, allow_single_file = True), srcs = attr.label_list(mandatory = True, allow_files = True), cmake_target = attr.string()),
)
