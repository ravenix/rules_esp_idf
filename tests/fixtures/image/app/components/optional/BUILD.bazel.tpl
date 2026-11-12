load("@rules_esp_idf//esp_idf:defs.bzl", "esp_idf_component")

package(default_visibility = ["//visibility:public"])

esp_idf_component(
    name = "optional",
    srcs = ["optional.cpp"],
)
