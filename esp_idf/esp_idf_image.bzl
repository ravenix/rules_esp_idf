"""Public chip-bound image macro with a literal chip attribute."""

load("//esp_idf/private/rules:image.bzl", _esp_idf_rule = "esp_idf_image")

esp_idf_image = _esp_idf_rule
