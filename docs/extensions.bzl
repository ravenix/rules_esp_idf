"""Side-effect-free API extraction from production extension schemas."""

# API extraction shares production schemas without provisioning repositories.
# buildifier: disable=bzl-visibility
load("//esp_idf/private/repositories:extension_schemas.bzl", "ESP_IDF_COMPONENT_MANAGER_MANIFEST_TAG", "ESP_IDF_PYTHON_TOOLS_TAG", "ESP_IDF_SDK_TAG")

def _esp_idf_documentation_impl(_ctx):
    fail("Documentation-only extension adapter")

esp_idf = module_extension(implementation = _esp_idf_documentation_impl, tag_classes = {"sdk": ESP_IDF_SDK_TAG})
esp_idf_component_manager = module_extension(implementation = _esp_idf_documentation_impl, tag_classes = {"from_manifest": ESP_IDF_COMPONENT_MANAGER_MANIFEST_TAG})
esp_idf_python_tools = module_extension(implementation = _esp_idf_documentation_impl, tag_classes = {"configure": ESP_IDF_PYTHON_TOOLS_TAG})
