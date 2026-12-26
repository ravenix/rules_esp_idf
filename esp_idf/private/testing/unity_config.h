/* Host-only Unity profile. Integer and pointer widths remain compiler-derived. */
#ifndef ESP_IDF_HOST_UNITY_CONFIG_H
#define ESP_IDF_HOST_UNITY_CONFIG_H

#if !defined(__GNUC__) && !defined(__clang__)
#error "SDK Unity TEST_CASE registration requires a GNU-compatible constructor toolchain"
#endif

#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"
#include "unity_test_runner.h"

void esp_idf_unity_output(int character);
#define UNITY_OUTPUT_CHAR(character) esp_idf_unity_output(character)

/* Origin: components/unity/include/unity_config.h in ESP-IDF.
 * Rationale: retain the SDK's error assertion shorthand without MCU hooks. */
#define TEST_ESP_OK(rc) TEST_ASSERT_EQUAL_HEX32(ESP_OK, rc)
#define TEST_ESP_ERR(error, rc) TEST_ASSERT_EQUAL_HEX32(error, rc)

#endif
