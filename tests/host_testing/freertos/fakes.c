#include "fakes.h"
#include "esp_log.h"
#include <string.h>

EspIdfTestFreeRtosState esp_idf_test_os;
static int esp_idf_queue_identity, esp_idf_receiver_identity;

void esp_idf_test_os_reset(void)
{
    memset(&esp_idf_test_os, 0, sizeof(esp_idf_test_os));
    esp_idf_test_os.receiver = (TaskHandle_t)&esp_idf_receiver_identity;
}

QueueHandle_t xQueueGenericCreate(UBaseType_t length, UBaseType_t size, uint8_t type)
{
    ++esp_idf_test_os.queue_calls;
    esp_idf_test_os.queue_length = length;
    esp_idf_test_os.item_size = size;
    esp_idf_test_os.queue_type = type;
    return esp_idf_test_os.queue_fails ? NULL : (QueueHandle_t)&esp_idf_queue_identity;
}

BaseType_t xTaskCreatePinnedToCore(TaskFunction_t task, const char *name,
                                 uint32_t stack, void *argument,
                                 UBaseType_t priority, TaskHandle_t *created,
                                 BaseType_t core)
{
    int index = esp_idf_test_os.task_calls++;
    (void)name;
    if (index >= 2 || !task) { esp_idf_test_os.unexpected = 1; return pdFAIL; }
    esp_idf_test_os.tasks[index] = task;
    esp_idf_test_os.arguments[index] = argument;
    esp_idf_test_os.stacks[index] = stack;
    esp_idf_test_os.priorities[index] = priority;
    esp_idf_test_os.cores[index] = core;
    if (created) *created = esp_idf_test_os.receiver;
    return pdPASS;
}

void vTaskDelay(TickType_t ticks)
{
    int index = esp_idf_test_os.delay_calls++;
    if (index >= 2) { esp_idf_test_os.unexpected = 1; return; }
    esp_idf_test_os.delays[index] = ticks;
}

/* These task bodies must not run: this fixture does not start a scheduler. */
void vTaskDelete(TaskHandle_t task) { (void)task; esp_idf_test_os.unexpected = 1; }
BaseType_t xQueueReceive(QueueHandle_t queue, void *output, TickType_t wait)
{ (void)queue; (void)output; (void)wait; esp_idf_test_os.unexpected = 1; return pdFALSE; }
BaseType_t xQueueGenericSend(QueueHandle_t queue, const void *input, TickType_t wait, BaseType_t position)
{ (void)queue; (void)input; (void)wait; (void)position; esp_idf_test_os.unexpected = 1; return pdFALSE; }
uint32_t ulTaskGenericNotifyTake(UBaseType_t index, BaseType_t clear, TickType_t wait)
{ (void)index; (void)clear; (void)wait; esp_idf_test_os.unexpected = 1; return 0; }
BaseType_t xTaskGenericNotify(TaskHandle_t task, UBaseType_t index, uint32_t value, eNotifyAction action, uint32_t *previous)
{ (void)task; (void)index; (void)value; (void)action; (void)previous; esp_idf_test_os.unexpected = 1; return pdFAIL; }

void esp_idf_test_log(char level, const char *tag, const char *format, ...)
{
    (void)tag; (void)format;
    esp_idf_test_os.log_errors += level == 'E';
}
