static volatile unsigned char esp_idf_ram_payload[] = "ESP_IDF_RAM_FIXTURE";

void app_main(void) {
    esp_idf_ram_payload[0] += 1;
}
