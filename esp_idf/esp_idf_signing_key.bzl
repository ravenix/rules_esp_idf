"""Explicit SDK signing key declaration and public verification artifact."""

load("//esp_idf/private/rules:security.bzl", _esp_idf_signing_key = "esp_idf_signing_key")

esp_idf_signing_key = _esp_idf_signing_key
