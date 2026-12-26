#include "unity.h"
#include "fakes.h"
#include "basic_freertos_smp_usage.h"

void setUp(void) { esp_idf_test_os_reset(); }
void tearDown(void)
{
    int unexpected = esp_idf_test_os.unexpected;
    esp_idf_test_os_reset();
    TEST_ASSERT_EQUAL_INT_MESSAGE(0, unexpected, "A task body or undeclared interaction ran without a scheduler");
}

TEST_CASE("queue creation failure is propagated", "[freertos][queue]")
{
    esp_idf_test_os.queue_fails = 1;
    TEST_ASSERT_EQUAL_INT(1, comp_queue_entry_func(0, NULL));
    TEST_ASSERT_EQUAL_INT(1, esp_idf_test_os.queue_calls);
    TEST_ASSERT_EQUAL_INT(1, esp_idf_test_os.log_errors);
    TEST_ASSERT_EQUAL_INT(0, esp_idf_test_os.task_calls);
    TEST_ASSERT_EQUAL_INT(0, esp_idf_test_os.delay_calls);
}

TEST_CASE("queue entry registers tasks and waits", "[freertos][queue]")
{
    TEST_ASSERT_EQUAL_INT(0, comp_queue_entry_func(0, NULL));
    /* Origin: msg_queue_len in original queue_example.c.
     * Rationale: verify the original example's declared queue capacity. */
    TEST_ASSERT_EQUAL_UINT(40, esp_idf_test_os.queue_length);
    TEST_ASSERT_EQUAL_UINT(sizeof(int), esp_idf_test_os.item_size);
    TEST_ASSERT_EQUAL_UINT(queueQUEUE_TYPE_SET, esp_idf_test_os.queue_type);
    TEST_ASSERT_EQUAL_INT(2, esp_idf_test_os.task_calls);
    TEST_ASSERT_NOT_NULL(esp_idf_test_os.tasks[0]);
    TEST_ASSERT_NOT_NULL(esp_idf_test_os.tasks[1]);
    TEST_ASSERT_TRUE(esp_idf_test_os.tasks[0] != esp_idf_test_os.tasks[1]);
    TEST_ASSERT_EQUAL_UINT(TASK_PRIO_3, esp_idf_test_os.priorities[0]);
    TEST_ASSERT_EQUAL_INT(tskNO_AFFINITY, esp_idf_test_os.cores[1]);
    TEST_ASSERT_EQUAL_INT(2, esp_idf_test_os.delay_calls);
    TEST_ASSERT_EQUAL_UINT(pdMS_TO_TICKS(COMP_LOOP_PERIOD), esp_idf_test_os.delays[0]);
    /* Origin: final delay in both original entry functions, in milliseconds. */
    TEST_ASSERT_EQUAL_UINT(500 / portTICK_PERIOD_MS, esp_idf_test_os.delays[1]);
}

TEST_CASE("notification entry forwards the receiver handle", "[freertos][notification]")
{
    TEST_ASSERT_EQUAL_INT(0, comp_task_notification_entry_func(0, NULL));
    TEST_ASSERT_EQUAL_INT(2, esp_idf_test_os.task_calls);
    TEST_ASSERT_NULL(esp_idf_test_os.arguments[0]);
    TEST_ASSERT_EQUAL_PTR(esp_idf_test_os.receiver, esp_idf_test_os.arguments[1]);
    TEST_ASSERT_EQUAL_INT(2, esp_idf_test_os.delay_calls);
    TEST_ASSERT_EQUAL_UINT(pdMS_TO_TICKS(COMP_LOOP_PERIOD), esp_idf_test_os.delays[0]);
}
