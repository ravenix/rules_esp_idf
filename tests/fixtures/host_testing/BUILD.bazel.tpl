load("@rules_cc//cc:cc_library.bzl", "cc_library")
load("@rules_cc//cc:cc_test.bzl", "cc_test")
load("@rules_esp_idf//esp_idf:defs.bzl", "esp_idf_component", "esp_idf_config", "esp_idf_image", "esp_idf_project")

cc_library(
    name = "logic",
    srcs = ["mean.c"],
    hdrs = ["testable.h"],
)

cc_test(
    name = "framework_free",
    size = "small",
    srcs = ["framework_free.cpp"],
    deps = [":logic"],
)

cc_test(
    name = "sdk_unity",
    size = "small",
    srcs = ["@sdk_sources//:examples/system/unit_test/components/testable/test/test_mean.c"],
    args = ["--unity-exclude-tag=fails"],
    deps = [
        ":logic",
        "@sdk//testing:unity_main",
    ],
)

esp_idf_component(
    name = "application",
    srcs = ["app_main.c"],
    deps = [
        ":logic",
        "@sdk//components:esp_system",
        "@sdk//components:freertos",
    ],
)

esp_idf_project(
    name = "project",
    project_name = "host_test_fixture",
    project_version = "1",
    deps = [":application"],
)

esp_idf_config(
    name = "configuration",
    build_system = "v1",
    project = ":project",
    sdk = "@sdk//:sdk",
)

esp_idf_image(
    name = "image",
    chip = "TEST_CHIP",
    config = ":configuration",
)
