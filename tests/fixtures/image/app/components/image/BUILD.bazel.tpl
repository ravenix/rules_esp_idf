load("@rules_esp_idf//esp_idf:defs.bzl", "esp_idf_component", "esp_idf_dependency_group", "esp_idf_kconfig")

package(default_visibility = ["//visibility:public"])

exports_files([
    "Kconfig",
    "Kconfig.secondary",
    "Kconfig.projbuild",
    "Kconfig.project_secondary",
])

esp_idf_dependency_group(
    name = "optional_branch",
    kconfig_conditions = [esp_idf_kconfig.equals("ESP_IDF_FIXTURE_OPTIONAL", True)],
    deps = ["//app/components/optional"],
)

esp_idf_component(
    name = "image",
    srcs = ["image.cpp"],
    hdrs = ["shared.h"],
    kconfig_inputs = ["//app/kconfig_support:Kconfig.feature"],
    kconfigs = [
        "Kconfig",
        "Kconfig.secondary",
    ],
    project_kconfigs = [
        "Kconfig.projbuild",
        "Kconfig.project_secondary",
    ],
    deps = [
        "//app/neutral",
        "//app/neutral:neutral_generated",
        "@esp_idf_build//components:esp_wifi",
        # The fixture uses the SDK default UART console and secondary USB console.
        "@esp_idf_build//components:esp_driver_uart",
        "@esp_idf_build//components:esp_driver_usb_serial_jtag",
        "@esp_idf_build//components:vfs",
        ":optional_branch",
    ],
)
