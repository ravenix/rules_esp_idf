"""Repository-phase resolver assertions, executable with bazel query only."""

# Tests exercise the actual internal contracts.
# buildifier: disable=bzl-visibility
load("//esp_idf/private/repositories:host_platforms.bzl", "esp_idf_current_host", "esp_idf_detect_host", "esp_idf_host_names", "esp_idf_host_platform")

# Tests exercise the actual internal contracts.
# buildifier: disable=bzl-visibility
load("//esp_idf/private/repositories:releases.bzl", "esp_idf_release_version")

# Tests exercise the actual internal contracts.
# buildifier: disable=bzl-visibility
load("//esp_idf/private/repositories:targets.bzl", "esp_idf_read_target")

# Tests exercise the actual internal contracts.
# buildifier: disable=bzl-visibility
load("//esp_idf/private/repositories:tools_manifest.bzl", "esp_idf_resolve_tools")

def _esp_idf_arm_host(name, default = None):
    return "linux-armhf" if name == "RULES_ESP_IDF_HOST" else default

def _esp_idf_impl(ctx):
    arm_ctx = struct(os = struct(name = "linux", arch = "armv7l"), getenv = _esp_idf_arm_host)
    if esp_idf_current_host(arm_ctx, "linux-armhf").name != "linux-armhf":
        fail("Explicit ARM ABI selection was ignored")
    if esp_idf_current_host(arm_ctx, "linux-armel").name != "linux-armel":
        fail("Explicit tool host must not consult ambient machine defaults")

    for os, arch, expected in [("Linux", "amd64", "linux-amd64"), ("linux", "x86_64", "linux-amd64"), ("linux", "aarch64", "linux-arm64"), ("linux", "i386", "linux-i686"), ("Mac OS X", "aarch64", "macos-arm64"), ("Darwin", "x86_64", "macos"), ("Windows 11", "amd64", "win64"), ("windows", "x86", "win32"), ("windows", "arm64", "win-arm64")]:
        actual = esp_idf_detect_host(os, arch)
        if actual.error or actual.name != expected:
            fail("Incorrect host detection: " + str(actual))
    for os, arch in [("linux", "armv7l"), ("linux", "armv8l"), ("linux", "riscv64"), ("plan9", "amd64"), ("macos", "i686")]:
        if not esp_idf_detect_host(os, arch).error:
            fail("Ambiguous/unknown host accepted: " + os + "/" + arch)
    for name in esp_idf_host_names():
        host = esp_idf_host_platform(name)
        if (host.executable_suffix == ".exe") != name.startswith("win"):
            fail("Incorrect executable suffix: " + name)
    if esp_idf_host_platform("linux-armhf").constraints == esp_idf_host_platform("linux-armel").constraints:
        fail("ARM32 execution constraints must distinguish floating-point ABIs")

    for value, tag, series in [("6.1", "v6.1", "6.1"), ("v6.0.2", "v6.0.2", "6.0"), ("v6.1-beta1", "v6.1-beta1", "6.1"), ("v6.1-rc2", "v6.1-rc2", "6.1")]:
        parsed = esp_idf_release_version(value)
        if parsed.error or parsed.tag != tag or parsed.series != series:
            fail("Incorrect release normalization: " + value)
    for value in ["latest", "master", "v6", "v6.1.2.3", "v6.01", "v6.1-beta", "v6.1-dev", "v6.1;bad"]:
        if not esp_idf_release_version(value).error:
            fail("Invalid release accepted: " + value)
    for index, case in enumerate(json.decode(ctx.read(ctx.attr.targets))):
        root = "target_" + str(index)
        chip = case["chip"]
        ctx.file(root + "/Kconfig", "")
        ctx.file(root + "/components/soc/" + chip + "/marker", "")
        ctx.file(root + "/tools/tools.json", json.encode(case["manifest"]))
        ctx.file(root + "/tools/cmake/toolchain-" + chip + ".cmake", case["toolchain"])
        target = esp_idf_read_target(ctx, root + "/Kconfig", chip)
        for field in ["triple", "compiler", "cpu"]:
            if case.get(field) and getattr(target, field) != case[field]:
                fail(chip + ": wrong " + field + ": " + str(target))
        selection = esp_idf_resolve_tools(case["manifest"], chip, "linux-amd64", compiler = target.compiler)
        if selection.error:
            fail(chip + ": " + selection.error)
    cases = json.decode(ctx.read(ctx.attr.cases))
    for case in cases:
        result = esp_idf_resolve_tools(case["manifest"], case.get("chip", "esp32c5"), case.get("host", "linux-amd64"), case.get("versions", {}), case.get("compiler"))
        if case.get("error"):
            if not result.error or case["error"] not in result.error:
                fail(case["name"] + ": expected error " + case["error"] + ", got " + str(result))
        else:
            if result.error:
                fail(case["name"] + ": " + result.error)
            if sorted(result.tools) != case.get("selected", ["cmake", "ninja", "riscv32-esp-elf"]):
                fail(case["name"] + ": unexpected selected tools")
            for name, expected in case.get("expected", {}).items():
                for key, value in expected.items():
                    if result.tools[name][key] != value:
                        fail(case["name"] + ": " + name + "." + key + " differs: " + repr(result.tools[name][key]))
    ctx.file("passed", str(len(cases)) + " resolver cases passed\n")
    ctx.file("BUILD.bazel", 'exports_files(["passed"])\n')

esp_idf_manifest_tests = repository_rule(implementation = _esp_idf_impl, attrs = {"cases": attr.label(mandatory = True, allow_single_file = True), "targets": attr.label(mandatory = True, allow_single_file = True)})
