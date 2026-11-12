#if !BOOTLOADER_BUILD || !NON_OS_BUILD
#error "Explicit bootloader entries must inherit the native SDK compilation context"
#endif
void esp_idf_fixture_boot_entry(void) {}
