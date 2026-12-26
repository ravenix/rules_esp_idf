#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>

static char *esp_idf_output;
static size_t esp_idf_length;
static size_t esp_idf_capacity;
static int esp_idf_capturing;
static int esp_idf_failed;

void esp_idf_unity_capture_begin(void)
{
    free(esp_idf_output);
    esp_idf_output = NULL;
    esp_idf_length = esp_idf_capacity = 0;
    esp_idf_failed = 0;
    esp_idf_capturing = 1;
}

char *esp_idf_unity_capture_end(void)
{
    char *result = esp_idf_output;
    esp_idf_capturing = 0;
    esp_idf_output = NULL;
    if (esp_idf_failed) { free(result); return NULL; }
    if (!result) result = calloc(1, 1);
    return result;
}

void esp_idf_unity_output(int character)
{
    putchar(character);
    if (!esp_idf_capturing || esp_idf_failed) return;
    if (esp_idf_length + 1 >= esp_idf_capacity) {
        /* Origin: adapter allocation policy, in bytes.
         * Rationale: a small buffer grows geometrically without truncation. */
        const size_t initial_capacity = 256;
        size_t capacity = esp_idf_capacity ? esp_idf_capacity * 2 : initial_capacity;
        char *replacement;
        if (esp_idf_capacity > SIZE_MAX / 2) { esp_idf_failed = 1; return; }
        replacement = realloc(esp_idf_output, capacity);
        if (!replacement) { esp_idf_failed = 1; return; }
        esp_idf_output = replacement;
        esp_idf_capacity = capacity;
    }
    esp_idf_output[esp_idf_length++] = (char)character;
    esp_idf_output[esp_idf_length] = '\0';
}
