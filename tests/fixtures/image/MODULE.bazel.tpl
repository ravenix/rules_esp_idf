module(name = "esp_idf_image_fixture")

bazel_dep(name = "rules_esp_idf", version = "0.0.0")
local_path_override(
    module_name = "rules_esp_idf",
    path = "RULES_ROOT",
)

bazel_dep(name = "rules_cc", version = "0.2.18")

include("//app:esp_idf.MODULE.bazel")
