#ifndef ESP_IDF_TEST_FREERTOS_FAKES_H
#define ESP_IDF_TEST_FREERTOS_FAKES_H
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"

/* Origin: each selected SDK example registers exactly two tasks and two delays.
 * Rationale: a bounded observation record for these examples, not a mock API. */
typedef struct {
    int queue_fails;
    int queue_calls;
    UBaseType_t queue_length;
    UBaseType_t item_size;
    uint8_t queue_type;
    int task_calls;
    TaskFunction_t tasks[2];
    void *arguments[2];
    uint32_t stacks[2];
    UBaseType_t priorities[2];
    BaseType_t cores[2];
    TaskHandle_t receiver;
    int delay_calls;
    TickType_t delays[2];
    int log_errors;
    int unexpected;
} EspIdfTestFreeRtosState;
extern EspIdfTestFreeRtosState esp_idf_test_os;
void esp_idf_test_os_reset(void);
#endif
