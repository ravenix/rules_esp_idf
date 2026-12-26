#include "unity.h"
#include <stdlib.h>
#include <string.h>

void setUp(void)
{
    const char *hook = getenv("ESP_IDF_UNITY_FIXTURE_HOOK");
    if (hook && !strcmp(hook, "setup")) TEST_FAIL_MESSAGE("setup failed");
}
void tearDown(void)
{
    const char *hook = getenv("ESP_IDF_UNITY_FIXTURE_HOOK");
    if (hook && !strcmp(hook, "teardown")) TEST_FAIL_MESSAGE("teardown failed");
}
TEST_CASE("pass <&\" ü", "[pass][suite]") { TEST_ASSERT_TRUE(1); }
TEST_CASE("assertion fails", "[fail][suite]") { TEST_FAIL_MESSAGE("PASS is text, <&\" and control \001"); }
TEST_CASE("ignored explicitly", "[ignore]") { TEST_IGNORE_MESSAGE("explicit reason"); }
TEST_CASE("premature exit", "[exit]") { exit(EXIT_SUCCESS); }
static void _esp_idf_stage_one(void) {}
static void _esp_idf_stage_two(void) {}
TEST_CASE_MULTIPLE_STAGES("device stages", "[device]", _esp_idf_stage_one, _esp_idf_stage_two);

static void _esp_idf_duplicate(void) {}
static void __attribute__((constructor)) _esp_idf_register_duplicates(void)
{
    static test_func functions[] = {_esp_idf_duplicate};
    /* Origin: two equal file/name identities at different source lines.
     * Rationale: they must be rejected instead of selected ambiguously. */
    static test_desc_t first = {"duplicate", "[duplicate]", functions, "duplicate.c", 1, 1, NULL, NULL};
    static test_desc_t second = {"duplicate", "[duplicate]", functions, "duplicate.c", 2, 1, NULL, NULL};
    unity_testcase_register(&first);
    unity_testcase_register(&second);
}
