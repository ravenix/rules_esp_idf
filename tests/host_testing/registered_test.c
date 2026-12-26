#include "unity.h"

static int esp_idf_setup_called;
void setUp(void) { esp_idf_setup_called = 1; }
void tearDown(void)
{
    int actual = esp_idf_setup_called;
    esp_idf_setup_called = 0;
    TEST_ASSERT_EQUAL_INT(1, actual);
}

TEST_CASE("C registration executes setup", "[host]")
{
    TEST_ASSERT_EQUAL_INT(1, esp_idf_setup_called);
}

TEST_CASE("SDK error assertions remain available", "[host]")
{
    TEST_ESP_OK(ESP_OK);
}
