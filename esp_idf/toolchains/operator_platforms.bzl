"""Local operator platforms inherit Bazel's public host platform."""

# Canonical names do not depend on SDKs, packages or worker inventories.
# buildifier: disable=unnamed-macro
def esp_idf_declare_operator_platforms():
    """Declare one host platform and explicit ARM32 floating-point ABI variants."""
    native.platform(name = "operator", parents = [str(Label("@platforms//host:host"))])
    for abi in ["linux-armel", "linux-armhf"]:
        native.platform(
            name = "operator_" + abi.replace("-", "_"),
            parents = [":operator"],
            constraint_values = [str(Label("//esp_idf/constraints:" + abi))],
        )
