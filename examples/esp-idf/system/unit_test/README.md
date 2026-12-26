# Original SDK Unity Tests On The Host

This standalone consumer uses ESP-IDF 6.1.1 and the original
`examples/system/unit_test/components/testable` sources. No source is copied or
modified. Unlike firmware migration examples, it selects no chip, configuration,
bootloader or package. It runs the selected cases as a normal host `cc_test`.

```sh
bazel test //:unit_test
```

The original test file contains two positive cases and one deliberately failing
case tagged `[fails]`. The target explicitly excludes that tag; it does not mark
failed assertions as successful. To demonstrate failure, run:

```sh
bazel test //:intentional_failure
```

This manual target executes the original negative case and must fail. It is not
part of wildcard test selection. The module regression also checks the original
unfiltered file and its JUnit failure count.

The ordinary `testable` cc_library exports the original header through native
`strip_include_prefix`, using the header's repository-relative path. No Bazel
execpath or canonical repository name is embedded. The Unity main is an explicit
dependency. A different framework can consume the same `testable` library with
its own main and assertions.

These host results establish calculation and SDK registration behavior, not
ESP ABI, scheduling or hardware operation. See the [host test contract](../../../../docs/reference/build/host-tests.md)
and [executed validation](../../../../docs/testing/host-unit-tests.md).
