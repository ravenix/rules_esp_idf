"""SDK selection owns source, Python and automatically registered execution capabilities."""

load("//esp_idf/private/repositories:extension_schemas.bzl", "ESP_IDF_SDK_TAG")
load("//esp_idf/private/repositories:releases.bzl", "esp_idf_sdk_sources_impl")

esp_idf = module_extension(
    implementation = esp_idf_sdk_sources_impl,
    tag_classes = {"sdk": ESP_IDF_SDK_TAG},
)
