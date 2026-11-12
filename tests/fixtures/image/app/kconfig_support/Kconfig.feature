config ESP_IDF_FIXTURE_OPTIONAL
    bool "Enable optional fixture component"
    depends on ESP_IDF_FIXTURE_COMPONENT_KCONFIG
    default n
