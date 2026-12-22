"""Pinned Bazel executables for isolated repository regression tests."""

# Origin: Exact releases.bazel.build URLs and upstream .sha256 sidecars.
# Rationale: Pinned test executables make isolated minimum/current Bazel regressions reproducible.
_ESP_IDF_BAZEL_BINARIES = {
    "9.0.2": {
        "darwin-arm64": {
            "sha256": "525cfcbf9790af7319ea78c9ff2053b8a5634013c41783440b5d82433f14d280",
            "url": "https://releases.bazel.build/9.0.2/release/bazel-9.0.2-darwin-arm64",
        },
        "darwin-x86_64": {
            "sha256": "982cfb5ef4fac51aca3520ce03aca19eed5492090b410d1e35cb81c4fd8a7ce8",
            "url": "https://releases.bazel.build/9.0.2/release/bazel-9.0.2-darwin-x86_64",
        },
        "linux-arm64": {
            "sha256": "e9fc2c7b0027619058acae81c063e5ced683cb0f1598e9373b4f752820c03adb",
            "url": "https://releases.bazel.build/9.0.2/release/bazel-9.0.2-linux-arm64",
        },
        "linux-x86_64": {
            "sha256": "422e7a1690b76d7e615c29091d3aca28d0bd3a93fe3c93cbefb8f72d774926d5",
            "url": "https://releases.bazel.build/9.0.2/release/bazel-9.0.2-linux-x86_64",
        },
        "windows-x86_64": {
            "sha256": "e45277210da3fc1999e474edce5d9e73b37a6fdc0b78418880d9adad12276c4e",
            "url": "https://releases.bazel.build/9.0.2/release/bazel-9.0.2-windows-x86_64.exe",
        },
    },
    "9.3.1": {
        "darwin-arm64": {
            "sha256": "19c4958626e0e3a564a61c2e85eeaab97b550a30632b82341191aa61ed0ccc1b",
            "url": "https://releases.bazel.build/9.3.1/release/bazel-9.3.1-darwin-arm64",
        },
        "darwin-x86_64": {
            "sha256": "01eb4368a9c331391448bc1f11b1bec4e57793a0cee0581579ee786cd26baf37",
            "url": "https://releases.bazel.build/9.3.1/release/bazel-9.3.1-darwin-x86_64",
        },
        "linux-arm64": {
            "sha256": "10ba9cb76d4ee748d274dcc2981992bb12b74a203dc41a9c2eceeb8f29359366",
            "url": "https://releases.bazel.build/9.3.1/release/bazel-9.3.1-linux-arm64",
        },
        "linux-x86_64": {
            "sha256": "7f775b54bbec487efaf0f49ccda1d2ed02cd34f582edfdd6aeeec76e39ef585c",
            "url": "https://releases.bazel.build/9.3.1/release/bazel-9.3.1-linux-x86_64",
        },
        "windows-x86_64": {
            "sha256": "12abcedb177ca1bd293875dd7d5aa1ebf4336cf44d406b597907932251cf9714",
            "url": "https://releases.bazel.build/9.3.1/release/bazel-9.3.1-windows-x86_64.exe",
        },
    },
}

def _esp_idf_bazel_impl(ctx):
    os_name = ctx.os.name.lower()
    arch = ctx.os.arch.lower()
    if arch not in ["aarch64", "arm64", "amd64", "x86_64"]:
        fail("No upstream regression-test Bazel binary for " + arch)
    cpu = "arm64" if arch in ["aarch64", "arm64"] else "x86_64"
    family = "windows" if "windows" in os_name else "darwin" if "mac" in os_name or "darwin" in os_name else "linux"
    key = family + "-" + cpu
    binaries = _ESP_IDF_BAZEL_BINARIES[ctx.attr.version]
    if key not in binaries:
        fail("No regression-test Bazel binary for " + key)
    record = binaries[key]
    filename = "bazel.exe" if family == "windows" else "bazel"
    ctx.download(url = record["url"], sha256 = record["sha256"], output = filename, executable = True)
    ctx.file("BUILD.bazel", 'exports_files(["' + filename + '"], visibility = ["//visibility:public"])\nfilegroup(name = "esp_idf_bazel", srcs = ["' + filename + '"], visibility = ["//visibility:public"])\n')
    return ctx.repo_metadata(reproducible = True)

_esp_idf_bazel = repository_rule(implementation = _esp_idf_bazel_impl, attrs = {"version": attr.string(mandatory = True)})

def _esp_idf_test_tools_impl(ctx):
    version = ctx.getenv("RULES_ESP_IDF_TEST_BAZEL_VERSION", "9.3.1")
    if version not in _ESP_IDF_BAZEL_BINARIES:
        fail("Unsupported regression-test Bazel version: " + version)
    _esp_idf_bazel(name = "esp_idf_test_bazel", version = version)
    return ctx.extension_metadata(reproducible = True)

esp_idf_test_tools = module_extension(implementation = _esp_idf_test_tools_impl, os_dependent = True, arch_dependent = True)
