load("@rules_cc//cc:defs.bzl", "cc_library")
load(":generate.bzl", "esp_idf_fixture_generate")

package(default_visibility = ["//visibility:public"])

cc_library(
    name = "neutral",
    srcs = ["neutral.c"],
)

esp_idf_fixture_generate(
    name = "generate",
    src = "generated.c.in",
)

cc_library(
    name = "neutral_generated",
    srcs = [":generate"],
)
