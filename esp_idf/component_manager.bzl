"""Manifest-driven source catalogs; chip and configuration belong only to BUILD."""

load("//esp_idf/private/repositories:component_catalog.bzl", "esp_idf_component_manager_impl")
load("//esp_idf/private/repositories:extension_schemas.bzl", "ESP_IDF_COMPONENT_MANAGER_MANIFEST_TAG")

esp_idf_component_manager = module_extension(
    implementation = esp_idf_component_manager_impl,
    os_dependent = True,
    arch_dependent = True,
    tag_classes = {"from_manifest": ESP_IDF_COMPONENT_MANAGER_MANIFEST_TAG},
)
