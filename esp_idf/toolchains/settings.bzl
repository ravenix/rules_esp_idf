"""Internal CMake-derived machine settings, independent of SDK repositories."""

EspIdfMachineSettingInfo = provider("One CMake-derived machine, C-dialect or libc build setting.", fields = {"value": "Resolved build-setting value."})

# Origin: esp_idf/toolchains/BUILD.bazel:esp_idf_machine_flags.
# Rationale: Stable module label; values arrive through the CMake-derived transition.
ESP_IDF_MACHINE_FLAGS = Label("//esp_idf/toolchains:esp_idf_machine_flags")

# Origin: esp_idf/toolchains/BUILD.bazel:c_flags.
# Rationale: Stable module label; C dialect flags come from the selected SDK model.
ESP_IDF_C_FLAGS = Label("//esp_idf/toolchains:c_flags")

# Origin: esp_idf/toolchains/BUILD.bazel:libc.
# Rationale: Stable module label; inspected compiler/SDK selection supplies the libc.
ESP_IDF_LIBC = Label("//esp_idf/toolchains:libc")

def _esp_idf_impl(ctx):
    return [EspIdfMachineSettingInfo(value = ctx.build_setting_value)]

esp_idf_machine_flags = rule(implementation = _esp_idf_impl, build_setting = config.string_list())
esp_idf_machine_string = rule(implementation = _esp_idf_impl, build_setting = config.string())

EspIdfChipSettingInfo = provider("Explicit analysis-time ESP-IDF chip selection.", fields = ["value"])

def _esp_idf_chip_setting_impl(ctx):
    return [EspIdfChipSettingInfo(value = ctx.build_setting_value)]

esp_idf_chip_setting = rule(implementation = _esp_idf_chip_setting_impl, build_setting = config.string(flag = True))
