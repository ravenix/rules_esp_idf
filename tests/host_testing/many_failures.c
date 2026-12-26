#include "unity.h"
#include <stdio.h>

/* Origin: an eight-bit process exit status wraps 256 to zero.
 * Rationale: the runner must normalize failures, never return their count. */
enum { ESP_IDF_FAILURE_COUNT = 256 };
static void _esp_idf_fail(void) { TEST_FAIL_MESSAGE("intentional failure"); }
static void __attribute__((constructor)) _esp_idf_register_failures(void)
{
    static test_desc_t cases[ESP_IDF_FAILURE_COUNT];
    static char names[ESP_IDF_FAILURE_COUNT][sizeof("failure_255")];
    static test_func functions[] = {_esp_idf_fail};
    int index;
    for (index = 0; index < ESP_IDF_FAILURE_COUNT; ++index) {
        snprintf(names[index], sizeof(names[index]), "failure_%03d", index);
        cases[index].name = names[index];
        cases[index].desc = "[failure]";
        cases[index].fn = functions;
        cases[index].file = __FILE__;
        cases[index].line = __LINE__;
        cases[index].test_fn_count = 1;
        unity_testcase_register(&cases[index]);
    }
}
