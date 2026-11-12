load("@rules_esp_idf//esp_idf:defs.bzl", "esp_idf_component", "esp_idf_config", "esp_idf_image", "esp_idf_import_project", "esp_idf_package", "esp_idf_partition", "esp_idf_project")

package(default_visibility = ["//visibility:public"])

exports_files([
    "main/main.cpp",
    "partitions.csv",
    "sdkconfig.common",
    "sdkconfig.factory",
    "sdkconfig.ota",
])

esp_idf_component(
    name = "main",
    srcs = ["main/main.cpp"],
    deps = ["//app/components/image"],
)

# Small application closure for focused linker/generator checks.
esp_idf_component(
    name = "minimal",
    srcs = ["main/minimal.c"],
    # The configured SDK catalog includes stdio's optional console adapters.
    deps = [
        "@esp_idf_build//components:esp_driver_uart",
        "@esp_idf_build//components:esp_driver_usb_serial_jtag",
    ],
)

# Additional bootloader dependencies preserve the SDK default startup closure.
esp_idf_component(
    name = "boot_entry",
    srcs = ["main/boot_entry.c"],
)

esp_idf_project(
    name = "factory_project",
    cmake_inputs = ["partitions.csv"],
    project_name = "fixture",
    project_version = "1",
    deps = [":main"],
)

esp_idf_project(
    name = "ota_project",
    cmake_inputs = ["partitions.csv"],
    project_name = "fixture",
    project_version = "1",
    deps = [":main"],
)

esp_idf_project(
    name = "minimal_configuration_project",
    cmake_inputs = ["partitions.csv"],
    project_name = "fixture",
    project_version = "1",
    deps = [":minimal"],
)

esp_idf_import_project(
    name = "custom_boot_image_config_project",
    srcs = ["@esp_idf_build//:bootloader"],
    cmake_lists = "@esp_idf_build_sources//:components/bootloader/subproject/CMakeLists.txt",
    kconfig_inputs = ["//app/kconfig_support:Kconfig.feature"],
    kconfigs = [
        "//app/components/image:Kconfig",
        "//app/components/image:Kconfig.secondary",
    ],
    project_kconfigs = [
        "//app/components/image:Kconfig.projbuild",
        "//app/components/image:Kconfig.project_secondary",
    ],
    deps = [] + [":boot_entry"],
)

esp_idf_project(
    name = "all_sdk_image_config_project",
    cmake_inputs = ["partitions.csv"],
    project_name = "fixture",
    project_version = "1",
    deps = [":minimal"] + ["@esp_idf_build//:components"],
)

esp_idf_import_project(
    name = "bootloader_all_sdk_image_config_project",
    srcs = ["@esp_idf_build//:bootloader"],
    cmake_lists = "@esp_idf_build_sources//:components/bootloader/subproject/CMakeLists.txt",
    kconfig_inputs = ["//app/kconfig_support:Kconfig.feature"],
    kconfigs = [
        "//app/components/image:Kconfig",
        "//app/components/image:Kconfig.secondary",
    ],
    project_kconfigs = [
        "//app/components/image:Kconfig.projbuild",
        "//app/components/image:Kconfig.project_secondary",
    ],
    deps = [] + ["@esp_idf_build//:components"],
)

esp_idf_config(
    name = "factory",
    build_system = "v2",
    defaults = [
        "sdkconfig.common",
        "sdkconfig.factory",
    ],
    project = ":factory_project",
    sdk = "@esp_idf_build//:sdk",
)

esp_idf_config(
    name = "ota",
    build_system = "v2",
    defaults = [
        "sdkconfig.common",
        "sdkconfig.ota",
    ],
    project = ":ota_project",
    sdk = "@esp_idf_build//:sdk",
)

esp_idf_config(
    name = "bootloader",
    build_system = "v2",
    defaults = [
        "sdkconfig.common",
        "sdkconfig.factory",
    ],
    project = "@esp_idf_build//:bootloader",
    sdk = "@esp_idf_build//:sdk",
)

esp_idf_config(
    name = "minimal_configuration",
    build_system = "v2",
    defaults = [
        "sdkconfig.common",
        "sdkconfig.factory",
    ],
    project = ":minimal_configuration_project",
    sdk = "@esp_idf_build//:sdk",
)

esp_idf_config(
    name = "custom_boot_image_config",
    build_system = "v2",
    defaults = [
        "sdkconfig.common",
        "sdkconfig.factory",
    ],
    project = ":custom_boot_image_config_project",
    sdk = "@esp_idf_build//:sdk",
)

esp_idf_config(
    name = "all_sdk_image_config",
    build_system = "v2",
    defaults = [
        "sdkconfig.common",
        "sdkconfig.factory",
    ],
    project = ":all_sdk_image_config_project",
    sdk = "@esp_idf_build//:sdk",
)

esp_idf_config(
    name = "bootloader_all_sdk_image_config",
    build_system = "v2",
    defaults = [
        "sdkconfig.common",
        "sdkconfig.factory",
    ],
    project = ":bootloader_all_sdk_image_config_project",
    sdk = "@esp_idf_build//:sdk",
)

esp_idf_image(
    name = "bootloader_image",
    chip = "esp32c5",
    config = ":bootloader",
)

esp_idf_image(
    name = "factory_image",
    chip = "esp32c5",
    config = ":factory",
)

esp_idf_image(
    name = "ota_image",
    chip = "esp32c5",
    config = ":ota",
)

esp_idf_image(
    name = "minimal_image",
    chip = "esp32c5",
    config = ":minimal_configuration",
)

esp_idf_image(
    name = "custom_boot_image",
    chip = "esp32c5",
    config = ":custom_boot_image_config",
)

# The aggregate resolves against each image's SDK/project catalog.
esp_idf_image(
    name = "all_sdk_image",
    chip = "esp32c5",
    config = ":all_sdk_image_config",
)

esp_idf_image(
    name = "bootloader_all_sdk_image",
    chip = "esp32c5",
    config = ":bootloader_all_sdk_image_config",
)

esp_idf_partition(
    name = "_bootloader",
    image = ":bootloader_image",
    layout = ":factory_image",
    partition = "bootloader",
)

esp_idf_partition(
    name = "factory_checked",
    image = ":factory_image",
    partition = "factory",
)

esp_idf_partition(
    name = "custom_boot_partition",
    image = ":custom_boot_image",
    layout = ":factory_image",
    partition = "bootloader",
)

esp_idf_partition(
    name = "ota_checked",
    image = ":ota_image",
    partition = "ota_0",
)

esp_idf_partition(
    name = "minimal_checked",
    image = ":minimal_image",
    partition = "factory",
)

esp_idf_package(
    name = "factory_package",
    partitions = [
        ":_bootloader",
        ":factory_checked",
    ],
)

esp_idf_package(
    name = "minimal_package",
    partitions = [
        ":minimal_checked",
        ":_bootloader",
    ],
)

esp_idf_package(
    name = "ota_package",
    partitions = [":ota_checked"],
)

filegroup(
    name = "images",
    srcs = [
        ":factory_package",
        ":ota_package",
    ],
)
