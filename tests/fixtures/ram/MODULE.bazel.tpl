module(name = "esp_idf_ram_fixture")

bazel_dep(name = "rules_esp_idf", version = "0.0.0")
local_path_override(
    module_name = "rules_esp_idf",
    path = "RULES_ROOT",
)

idf = use_extension("@rules_esp_idf//esp_idf:extensions.bzl", "esp_idf")
idf.sdk(
    name = "esp_idf_build",
    version = "6.1",
)
use_repo(idf, "esp_idf_build")
