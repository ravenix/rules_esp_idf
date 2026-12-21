load("@rules_esp_idf//esp_idf:defs.bzl", "esp_idf_component", "esp_idf_config", "esp_idf_image", "esp_idf_import_project", "esp_idf_package", "esp_idf_partition", "esp_idf_project")

package(default_visibility = ["//visibility:public"])

esp_idf_component(
    name = "main",
    srcs = ["main.c"],
)

esp_idf_project(
    name = "native_project",
    project_name = "ram_fixture",
    project_version = "1",
    deps = [":main"],
)

esp_idf_import_project(
    name = "imported_project",
    srcs = glob(["imported/**"]),
    cmake_lists = "imported/CMakeLists.txt",
)

[
    esp_idf_config(
        name = name + "_config",
        build_system = "v1",
        defaults = [
            "sdkconfig.common",
            defaults,
        ],
        project = project,
        sdk = "@esp_idf_build//:sdk",
    )
    for name, defaults, project in [
        ("native_ram", "sdkconfig.ram", ":native_project"),
        ("imported_ram", "sdkconfig.ram", ":imported_project"),
        ("native_pure", "sdkconfig.pure", ":native_project"),
        ("imported_pure", "sdkconfig.pure", ":imported_project"),
        ("native_flash", "sdkconfig.flash", ":native_project"),
    ]
]

[
    esp_idf_image(
        name = name + "_image",
        chip = "esp32c5",
        config = ":" + name + "_config",
    )
    for name in [
        "native_ram",
        "imported_ram",
        "native_pure",
        "imported_pure",
        "native_flash",
    ]
]

esp_idf_partition(
    name = "flash_partition",
    image = ":native_flash_image",
    partition = "factory",
)

esp_idf_package(
    name = "flash_package",
    partitions = [":flash_partition"],
)

[
    esp_idf_partition(
        name = name + "_partition",
        image = ":" + name + "_image",
        layout = ":native_flash_image",
        partition = "factory",
    )
    for name in [
        "native_ram",
        "native_pure",
    ]
]
