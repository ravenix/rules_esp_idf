#include "unity_host.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

typedef struct {
    test_desc_t test;
    char *name;
    char *output;
    int failed;
    int ignored;
} EspIdfUnityCase;

static int esp_idf_completed;

static void _esp_idf_exit_guard(void)
{
    if (!esp_idf_completed) {
        fputs("Unity host test exited before completing its selected inventory\n", stderr);
        fflush(NULL);
        _Exit(EXIT_FAILURE);
    }
}

/* XML 1.0 escaping. Source names and assertion messages are UTF-8. */
static void _esp_idf_xml(FILE *stream, const char *text)
{
    const unsigned char *next = (const unsigned char *)(text ? text : "");
    for (; *next; ++next) {
        switch (*next) {
        case '&': fputs("&amp;", stream); break;
        case '<': fputs("&lt;", stream); break;
        case '>': fputs("&gt;", stream); break;
        case '"': fputs("&quot;", stream); break;
        case '\'': fputs("&apos;", stream); break;
        default:
            if (*next < ' ' && *next != '\n' && *next != '\r' && *next != '\t')
                fputs("&#xfffd;", stream);
            else fputc(*next, stream);
        }
    }
}

static int _esp_idf_report(EspIdfUnityCase *cases, size_t count, const char *error)
{
    const char *path = getenv("XML_OUTPUT_FILE");
    FILE *stream;
    size_t index, failures = 0, ignored = 0;
    if (!path || !*path) return 1;
    stream = fopen(path, "w");
    if (!stream) { perror("Cannot write Unity JUnit report"); return 0; }
    for (index = 0; index < count; ++index) {
        failures += cases[index].failed != 0;
        ignored += cases[index].ignored != 0;
    }
    fputs("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<testsuites><testsuite name=\"ESP-IDF Unity\"", stream);
    fprintf(stream, " tests=\"%zu\" failures=\"%zu\" skipped=\"%zu\" errors=\"%d\">\n",
            error ? (size_t)1 : count, failures, ignored, error != NULL);
    if (error) {
        fputs("<testcase name=\"Unity host adapter\"><error message=\"", stream);
        _esp_idf_xml(stream, error);
        fputs("\"/></testcase>\n", stream);
    }
    for (index = 0; index < count; ++index) {
        EspIdfUnityCase *item = &cases[index];
        fputs("<testcase classname=\"", stream);
        _esp_idf_xml(stream, item->test.file);
        fputs("\" name=\"", stream);
        _esp_idf_xml(stream, item->test.name);
        fprintf(stream, "\" line=\"%d\">", item->test.line);
        if (item->failed || item->ignored) {
            fputs(item->failed ? "<failure message=\"Unity assertion failed\">" : "<skipped>", stream);
            _esp_idf_xml(stream, item->output);
            fputs(item->failed ? "</failure>" : "</skipped>", stream);
        }
        fputs("<system-out>", stream);
        _esp_idf_xml(stream, item->output);
        fputs("</system-out></testcase>\n", stream);
    }
    fputs("</testsuite></testsuites>\n", stream);
    {
        int failed = ferror(stream);
        if (fclose(stream)) failed = 1;
        if (failed) fputs("Cannot finish Unity JUnit report\n", stderr);
        return !failed;
    }
}

static int _esp_idf_error(const char *message)
{
    fprintf(stderr, "%s\n", message);
    _esp_idf_report(NULL, 0, message);
    esp_idf_completed = 1;
    return EXIT_FAILURE;
}

/* '*' matches any byte sequence, '?' matches one byte, otherwise literal. */
static int _esp_idf_matches(const char *pattern, const char *name)
{
    const char *star = NULL, *retry = NULL;
    if (!pattern || !*pattern) return 1;
    while (*name) {
        if (*pattern == '?' || *pattern == *name) { ++pattern; ++name; }
        else if (*pattern == '*') { star = pattern++; retry = name; }
        else if (star) { pattern = star + 1; name = ++retry; }
        else return 0;
    }
    while (*pattern == '*') ++pattern;
    return *pattern == '\0';
}

static int _esp_idf_has_tag(const char *description, const char *tag)
{
    size_t length = strlen(tag);
    const char *start = description ? description : "";
    while ((start = strchr(start, '[')) != NULL) {
        const char *end = strchr(++start, ']');
        if (!end) return 0;
        if ((size_t)(end - start) == length && strncmp(start, tag, length) == 0) return 1;
        start = end + 1;
    }
    return 0;
}

static int _esp_idf_compare(const void *left, const void *right)
{
    return strcmp(((const EspIdfUnityCase *)left)->name, ((const EspIdfUnityCase *)right)->name);
}

static void _esp_idf_free(EspIdfUnityCase *cases, size_t count)
{
    size_t index;
    for (index = 0; index < count; ++index) { free(cases[index].name); free(cases[index].output); }
    free(cases);
}

int main(int argc, char **argv)
{
    const char *filter = getenv("TESTBRIDGE_TEST_ONLY");
    const char *shards = getenv("TEST_TOTAL_SHARDS");
    const char *shard = getenv("TEST_SHARD_INDEX");
    EspIdfUnityCase *cases;
    size_t count, selected = 0, index;
    int argument, failed = 0;
    if (atexit(_esp_idf_exit_guard)) return _esp_idf_error("Cannot install Unity exit guard");
    if ((shards && strcmp(shards, "0") && strcmp(shards, "1")) || (shard && strcmp(shard, "0")))
        return _esp_idf_error("Unity host adapter does not support test sharding");
    for (argument = 1; argument < argc; ++argument) {
        const char *tag = NULL;
        if (!strncmp(argv[argument], "--unity-tag=", strlen("--unity-tag="))) tag = argv[argument] + strlen("--unity-tag=");
        else if (!strncmp(argv[argument], "--unity-exclude-tag=", strlen("--unity-exclude-tag="))) tag = argv[argument] + strlen("--unity-exclude-tag=");
        else return _esp_idf_error("Unknown Unity host argument; use --unity-tag=TAG or --unity-exclude-tag=TAG");
        if (!*tag || strchr(tag, '[') || strchr(tag, ']')) return _esp_idf_error("Unity tag must be nonempty and contain no brackets");
    }
    if (!esp_idf_unity_registry_valid() || unity_get_test_count() == 0)
        return _esp_idf_error("Invalid or empty Unity host inventory");
    count = (size_t)unity_get_test_count();
    if (count > SIZE_MAX / sizeof(*cases)) return _esp_idf_error("Unity inventory is too large");
    cases = calloc(count, sizeof(*cases));
    if (!cases) return _esp_idf_error("Cannot allocate Unity inventory");
    for (index = 0; index < count; ++index) {
        test_desc_t test;
        char *name;
        size_t length;
        int include;
        unity_get_test_info((int)index, &test);
        if (strlen(test.file) > SIZE_MAX - strlen(test.name) - sizeof("::")) {
            _esp_idf_free(cases, selected);
            return _esp_idf_error("Unity case identity is too large");
        }
        length = strlen(test.file) + strlen(test.name) + sizeof("::");
        name = malloc(length);
        if (!name) { _esp_idf_free(cases, selected); return _esp_idf_error("Cannot allocate Unity case identity"); }
        snprintf(name, length, "%s::%s", test.file, test.name);
        include = _esp_idf_matches(filter, name);
        for (argument = 1; argument < argc; ++argument) {
            int exclude = !strncmp(argv[argument], "--unity-exclude-tag=", strlen("--unity-exclude-tag="));
            const char *tag = strchr(argv[argument], '=') + 1;
            if (_esp_idf_has_tag(test.desc, tag) == exclude) include = 0;
        }
        if (!include) { free(name); continue; }
        if (!esp_idf_unity_case_supported(&test)) {
            fprintf(stderr, "Unsupported Unity host case: %s\n", name);
            free(name); _esp_idf_free(cases, selected);
            return _esp_idf_error("Selected Unity case requires unsupported device/reset/heap behavior");
        }
        cases[selected].name = name;
        cases[selected++].test = test;
    }
    if (!selected) { free(cases); return _esp_idf_error("Unity filter selected no test cases"); }
    qsort(cases, selected, sizeof(*cases), _esp_idf_compare);
    for (index = 1; index < selected; ++index) {
        if (!strcmp(cases[index - 1].name, cases[index].name)) {
            _esp_idf_free(cases, selected);
            return _esp_idf_error("Ambiguous Unity identity: duplicate file and test name");
        }
    }
    UNITY_BEGIN();
    for (index = 0; index < selected; ++index) {
        EspIdfUnityCase *item = &cases[index];
        UNITY_COUNTER_TYPE failures = Unity.TestFailures, ignored = Unity.TestIgnores, total = Unity.NumberOfTests;
        printf("[Unity host] %s\n", item->name);
        Unity.TestFile = item->test.file;
        esp_idf_unity_capture_begin();
        UnityDefaultTestRun(item->test.fn[0], item->test.name, item->test.line);
        item->output = esp_idf_unity_capture_end();
        if (!item->output || Unity.NumberOfTests != total + 1) {
            _esp_idf_free(cases, selected);
            return _esp_idf_error("Cannot capture a consistent Unity case result");
        }
        item->failed = Unity.TestFailures != failures;
        item->ignored = Unity.TestIgnores != ignored;
        failed |= item->failed;
    }
    failed |= UNITY_END() != 0;
    if (!_esp_idf_report(cases, selected, NULL)) failed = 1;
    _esp_idf_free(cases, selected);
    esp_idf_completed = 1;
    return failed ? EXIT_FAILURE : EXIT_SUCCESS;
}
