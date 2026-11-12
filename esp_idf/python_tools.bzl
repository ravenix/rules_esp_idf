"""Public configuration of the independent reviewed Python bootstrap tools."""

load("//esp_idf/private/repositories:extension_schemas.bzl", "ESP_IDF_PYTHON_TOOLS_TAG")
load("//esp_idf/private/repositories:python_tools.bzl", "esp_idf_python_tools_impl")

esp_idf_python_tools = module_extension(
    implementation = esp_idf_python_tools_impl,
    os_dependent = True,
    arch_dependent = True,
    tag_classes = {"configure": ESP_IDF_PYTHON_TOOLS_TAG},
)
