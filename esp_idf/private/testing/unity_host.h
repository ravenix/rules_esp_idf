#ifndef ESP_IDF_UNITY_HOST_H
#define ESP_IDF_UNITY_HOST_H
#include "unity.h"
int esp_idf_unity_registry_valid(void);
int esp_idf_unity_case_supported(const test_desc_t *test);
void esp_idf_unity_capture_begin(void);
char *esp_idf_unity_capture_end(void);
#endif
