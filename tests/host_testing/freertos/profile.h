/* An explicit test-only profile for original SDK FreeRTOS headers, not a
 * scheduler or a firmware sdkconfig. It defines no ESP chip capabilities. */
#ifndef ESP_IDF_TEST_FREERTOS_PROFILE_H
#define ESP_IDF_TEST_FREERTOS_PROFILE_H
/* Origin: components/freertos/Kconfig: FREERTOS_HZ default and task-name bound.
 * Rationale: deterministic tick conversion and SDK header layout in this fixture. */
#define CONFIG_FREERTOS_HZ 100
#define CONFIG_FREERTOS_MAX_TASK_NAME_LEN 16
/* Origin: fixture policy: only API interaction is exercised, without a kernel.
 * Rationale: one header configuration, no timers, hooks, TLS or registry state. */
#define CONFIG_FREERTOS_NUMBER_OF_CORES 1
#define CONFIG_FREERTOS_TASK_NOTIFICATION_ARRAY_ENTRIES 1
#define CONFIG_FREERTOS_THREAD_LOCAL_STORAGE_POINTERS 0
#define CONFIG_FREERTOS_QUEUE_REGISTRY_SIZE 0
#define CONFIG_FREERTOS_CHECK_STACKOVERFLOW_NONE 1
#define CONFIG_FREERTOS_ENABLE_BACKWARD_COMPATIBILITY 1
#include "freertos/idf_additions.h"
#endif
