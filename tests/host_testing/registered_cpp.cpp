#include "unity.h"

TEST_CASE("C++ registration survives archive extraction", "[host][cpp]")
{
    const int value = 42;
    TEST_ASSERT_EQUAL_INT(42, value);
}
