"""Command selection settings are cleared at package and runtime boundaries."""

# Origin: tools/BUILD.bazel:package.
# Rationale: Public operator setting label; must never enter image action inputs.
ESP_IDF_COMMAND_PACKAGE = str(Label("//tools:package"))

# Origin: tools/BUILD.bazel:port.
# Rationale: Public operator setting label; device values remain local to flashing.
ESP_IDF_COMMAND_PORT = str(Label("//tools:port"))

def esp_idf_cleared_command_selection():
    """Return neutral settings after the label flag has selected its actual target."""
    return {ESP_IDF_COMMAND_PACKAGE: str(Label("//:_unconfigured")), ESP_IDF_COMMAND_PORT: ""}

# Bazel callback signatures retain parameters even when no inputs are needed.
# buildifier: disable=unused-variable
def _esp_idf_package_transition_impl(settings, attr):
    return esp_idf_cleared_command_selection()

esp_idf_package_transition = transition(
    implementation = _esp_idf_package_transition_impl,
    inputs = [],
    outputs = [ESP_IDF_COMMAND_PACKAGE, ESP_IDF_COMMAND_PORT],
)

EspIdfCommandPortInfo = provider("Operator-only serial port setting.", fields = ["value"])

def _esp_idf_command_port_impl(ctx):
    return [EspIdfCommandPortInfo(value = ctx.build_setting_value)]

esp_idf_command_port = rule(implementation = _esp_idf_command_port_impl, build_setting = config.string(flag = True))
