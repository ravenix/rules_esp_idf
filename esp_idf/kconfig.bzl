"""Composable execution-time conditions on resolved Kconfig values.

Use esp_idf_kconfig.equals(symbol, value), all_of(conditions), any_of(conditions)
and not_(condition) in esp_idf_dependency_group.kconfig_conditions. Values are
opaque declaration strings, never Bazel selects or executable expressions.
"""

load("//esp_idf/private/rules:kconfig_conditions.bzl", _esp_idf_kconfig = "esp_idf_kconfig")

esp_idf_kconfig = _esp_idf_kconfig
