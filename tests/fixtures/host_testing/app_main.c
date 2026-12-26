#include "testable.h"
void app_main(void)
{
    const int values[] = {1, 3, 5};
    volatile int result = testable_mean(values, 3);
    (void)result;
}
