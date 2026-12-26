/* Explicit test-local replacement for the two logging macros used by the
 * selected examples. This is not a public logging port or SDK header catalog. */
#ifndef ESP_IDF_TEST_LOG_H
#define ESP_IDF_TEST_LOG_H
void esp_idf_test_log(char level, const char *tag, const char *format, ...);
#define ESP_LOGI(tag, ...) esp_idf_test_log('I', tag, __VA_ARGS__)
#define ESP_LOGE(tag, ...) esp_idf_test_log('E', tag, __VA_ARGS__)
#endif
