#include "unity_host.h"
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static test_desc_t *esp_idf_first;
static test_desc_t *esp_idf_last;
static int esp_idf_count;
static int esp_idf_invalid;

/* Foreign SDK callback: its header owns this name and descriptor ABI. */
void unity_testcase_register(test_desc_t *test)
{
    test_desc_t *current;
    if (!test || esp_idf_count == INT_MAX) {
        esp_idf_invalid = 1;
        return;
    }
    for (current = esp_idf_first; current; current = current->next) {
        if (current == test) {
            esp_idf_invalid = 1;
            return;
        }
    }
    test->next = NULL;
    if (esp_idf_last) esp_idf_last->next = test;
    else esp_idf_first = test;
    esp_idf_last = test;
    ++esp_idf_count;
}

int esp_idf_unity_registry_valid(void)
{
    test_desc_t *test;
    if (esp_idf_invalid) return 0;
    for (test = esp_idf_first; test; test = test->next) {
        if (!test->name || !*test->name || !test->file || !test->fn || test->line < 0)
            return 0;
    }
    return 1;
}

int esp_idf_unity_case_supported(const test_desc_t *test)
{
    /* Origin: SDK unity_runner.c and TEST_CASE_MULTIPLE_* in its header.
     * Rationale: these cases require device/reset coordination or heap hooks. */
    return test->test_fn_count == 1 && test->fn[0] &&
        (!test->desc || (!strstr(test->desc, "[multi_stage]") &&
                         !strstr(test->desc, "[multi_device]") &&
                         !strstr(test->desc, "[leaks")));
}

int unity_get_test_count(void) { return esp_idf_count; }

bool unity_get_test_info(int index, test_desc_t *output)
{
    const test_desc_t *test = esp_idf_first;
    if (!output || index < 0) return false;
    while (test && index--) test = test->next;
    if (!test) return false;
    *output = *test;
    return true;
}

static void _esp_idf_unity_run(const test_desc_t *test)
{
    if (!esp_idf_unity_case_supported(test)) {
        fprintf(stderr, "Unsupported Unity host case: %s\n", test->name);
        exit(EXIT_FAILURE);
    }
    Unity.TestFile = test->file;
    UnityDefaultTestRun(test->fn[0], test->name, test->line);
}

void unity_run_test_by_index(int index)
{
    test_desc_t test;
    if (!unity_get_test_info(index, &test)) {
        fprintf(stderr, "Invalid Unity test index: %d\n", index);
        exit(EXIT_FAILURE);
    }
    _esp_idf_unity_run(&test);
}

void unity_run_test_by_name(const char *name)
{
    const test_desc_t *test;
    for (test = esp_idf_first; test; test = test->next)
        if (strcmp(test->name, name) == 0) _esp_idf_unity_run(test);
}

void unity_run_tests_by_tag(const char *tag, bool invert)
{
    const test_desc_t *test;
    for (test = esp_idf_first; test; test = test->next)
        if ((test->desc && strstr(test->desc, tag) != NULL) != invert)
            _esp_idf_unity_run(test);
}

void unity_run_all_tests(void)
{
    const test_desc_t *test;
    for (test = esp_idf_first; test; test = test->next) _esp_idf_unity_run(test);
}

void unity_run_menu(void)
{
    fputs("Interactive Unity menus are unavailable in host tests\n", stderr);
    exit(EXIT_FAILURE);
}

/* Origin: Unity's setUp/tearDown protocol. SDK TEST_CASE already requires
 * GNU/Clang constructors. Weak defaults let tests own the ordinary hooks. */
void __attribute__((weak)) setUp(void) {}
void __attribute__((weak)) tearDown(void) {}
