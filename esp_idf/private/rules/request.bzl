"""Private entry selection, removed before canonical compilation dependencies."""

ESP_IDF_LINK_DEPENDENCIES = Label("//:link_dependencies")
ESP_IDF_IMAGE_REQUEST = Label("//:image_request")
ESP_IDF_ENTRY_TESTONLY = Label("//:entry_testonly")
ESP_IDF_NO_DEPENDENCIES = Label("//:_unconfigured")

def esp_idf_cleared_request():
    """Cleared request.

    Returns:
        The selected value or declared provider contract.
    """
    return {str(ESP_IDF_LINK_DEPENDENCIES): str(ESP_IDF_NO_DEPENDENCIES), str(ESP_IDF_IMAGE_REQUEST): False, str(ESP_IDF_ENTRY_TESTONLY): False}

# Bazel callback signatures retain parameters even when no inputs are needed.
# buildifier: disable=unused-variable
def _esp_idf_clear_request_impl(settings, attr):
    return esp_idf_cleared_request()

esp_idf_clear_request_transition = transition(
    implementation = _esp_idf_clear_request_impl,
    inputs = [],
    outputs = [str(ESP_IDF_LINK_DEPENDENCIES), str(ESP_IDF_IMAGE_REQUEST), str(ESP_IDF_ENTRY_TESTONLY)],
)

# Bazel callback signatures retain parameters even when no inputs are needed.
# buildifier: disable=unused-variable
def _esp_idf_request_flag_impl(ctx):
    return []

esp_idf_request_flag = rule(implementation = _esp_idf_request_flag_impl, build_setting = config.bool(flag = False))
