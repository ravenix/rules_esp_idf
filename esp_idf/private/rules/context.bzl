"""Unconfigured sentinel used by normalized Python/operator tool transitions."""

EspIdfMissingContextInfo = provider("No image analysis context.", fields = {})

def _esp_idf_unconfigured_impl(_ctx):
    return [EspIdfMissingContextInfo()]

esp_idf_unconfigured_context = rule(implementation = _esp_idf_unconfigured_impl)
