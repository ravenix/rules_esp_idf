"""Public extension contracts shared by production and API extraction."""

# Origin: Public esp_idf module extension in extensions.bzl.
# Rationale: Declared API schema, shared with Stardoc; not inferred from selected SDK contents.
ESP_IDF_SDK_TAG = tag_class(attrs = {
    "name": attr.string(mandatory = True, doc = "Independent SDK facade name; also exports <name>_sources with original source File labels."),
    "version": attr.string(doc = "Exact reviewed SDK release; exclusive with source/constraints."),
    "source": attr.label(allow_single_file = True, doc = "Existing SDK root Kconfig; requires matching constraints."),
    "constraints": attr.label(allow_single_file = True, doc = "Matching SDK Python constraints for explicit sources."),
    "execution_hosts": attr.string_list(default = ["local"], doc = "SDK tool inventory by tools.json host, including local; Bazel chooses the actual execution platform. Empty permits source-only use."),
    "package_index": attr.string(doc = "Optional SDK package mirror; empty retains the reviewed tooling defaults."),
    "python_version": attr.string(doc = "Explicit Python major.minor; empty selects the actual SDK-series catalog version."),
    "python_interpreter": attr.label(allow_single_file = True, doc = "Optional explicit host interpreter for this SDK; requires python_version. BUILD tools still use the matching rules_python toolchain."),
})

# Origin: Public esp_idf_python_tools extension in python_tools.bzl.
# Rationale: Reviewed provisioning-tool override API, independent of SDK runtime packages.
ESP_IDF_PYTHON_TOOLS_TAG = tag_class(attrs = {
    "index_url": attr.string(doc = "Reviewed tooling mirror; root configuration overrides dependency defaults."),
    "host": attr.string(doc = "Named host or local policy overriding the module declaration."),
    "interpreter": attr.label(allow_single_file = True, doc = "Bootstrap host interpreter; requires python_version."),
    "python_version": attr.string(doc = "Bootstrap interpreter major.minor; requires interpreter."),
})

# Origin: Public component_manager.bzl from_manifest extension API.
# Rationale: Explicit acquisition/override schema; unselected manifests are not discovered.
ESP_IDF_COMPONENT_MANAGER_MANIFEST_TAG = tag_class(attrs = {
    "name": attr.string(mandatory = True),
    "manifest": attr.label(mandatory = True, allow_single_file = True),
    "sdk": attr.label(mandatory = True, doc = "Direct SDK repository anchor @<sdk>//:sdk."),
    "provided_dependencies": attr.string_keyed_label_dict(allow_files = True, doc = "Source-resolved identities, with optional namespace, mapped to original manifest anchors."),
    "download_dependencies": attr.bool(default = True),
    "dependency_environment": attr.string_dict(doc = "Non-secret manifest parameters; SDK acquisition/update/submodule controls are reserved."),
    "refresh": attr.string(doc = "Explicit registry/Git metadata refresh discriminator."),
})
