#ifdef UNITY_INCLUDE_CONFIG_H
#error "Unity settings leaked into a framework-independent consumer"
#endif
extern "C" {
#include "testable.h"
}
#include <cstdlib>
#include <vector>

int main()
{
    const std::vector<int> values{1, 3, 5};
    return testable_mean(values.data(), static_cast<int>(values.size())) == 3
        ? EXIT_SUCCESS : EXIT_FAILURE;
}
