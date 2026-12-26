#include "unity.h"
#include "fakes.h"
#include "basic_freertos_smp_usage.h"

TEST_CASE("wrong delay expectation fails", "[negative]")
{
    comp_queue_entry_func(0, NULL);
    TEST_ASSERT_EQUAL_UINT_MESSAGE(0, esp_idf_test_os.delays[0], "counterprobe: example must request a nonzero delay");
}
TEST_CASE("wrong receiver expectation fails", "[negative]")
{
    comp_task_notification_entry_func(0, NULL);
    TEST_ASSERT_NULL_MESSAGE(esp_idf_test_os.arguments[1], "counterprobe: receiver handle must be forwarded");
}
TEST_CASE("unexpected task operation fails in teardown", "[negative]")
{
    xQueueReceive(NULL, NULL, 0);
}
