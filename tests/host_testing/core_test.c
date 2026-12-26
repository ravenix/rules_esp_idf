#include "unity.h"

void setUp(void) {}
void tearDown(void) {}

static void esp_idf_core_assertions(void)
{
    TEST_ASSERT_EQUAL_INT(4, 2 + 2);
    TEST_ASSERT_EQUAL_PTR(NULL, NULL);
    TEST_ESP_OK(ESP_OK);
    TEST_ESP_ERR(ESP_ERR_INVALID_ARG, ESP_ERR_INVALID_ARG);
}

int main(void)
{
    UNITY_BEGIN();
    RUN_TEST(esp_idf_core_assertions);
    return UNITY_END() != 0;
}
