"""Pure Starlark contracts for release and execution-host selection."""

load("@bazel_skylib//lib:unittest.bzl", "asserts", "unittest")
load("//esp_idf:kconfig.bzl", "esp_idf_kconfig")

# Tests exercise the actual internal contracts.
# buildifier: disable=bzl-visibility
load("//esp_idf/private/repositories:host_platforms.bzl", "esp_idf_current_host", "esp_idf_detect_host", "esp_idf_host_names", "esp_idf_host_platform")

# Tests exercise the actual internal contracts.
# buildifier: disable=bzl-visibility
load("//esp_idf/private/repositories:release_metadata.bzl", "esp_idf_release_version")

# Tests exercise the actual internal contracts.
# buildifier: disable=bzl-visibility
load("//esp_idf/private/repositories:releases.bzl", "esp_idf_latest_release", "esp_idf_release_selection")

# Tests exercise declared-File projection without an SDK or image analysis.
# buildifier: disable=bzl-visibility
load("//esp_idf/private/rules:component_inputs.bzl", "esp_idf_component_includes", "esp_idf_is_translation_unit")

def _esp_idf_component_inputs_impl(ctx):
    env = unittest.begin(ctx)
    owner = struct(workspace_name = "sdk+canonical")
    header = struct(short_path = "../sdk+canonical/components/plugins/include/nested/api.h", path = "external/sdk+canonical/components/plugins/include/nested/api.h", owner = owner, is_source = True, is_directory = False, extension = "h")
    generated = struct(short_path = "../sdk+canonical/components/plugins/include/generated.h", path = "bazel-out/config/bin/external/sdk+canonical/components/plugins/include/generated.h", owner = owner, is_source = False, is_directory = False, extension = "h")
    label = struct(workspace_root = "", package = "app")
    asserts.equals(env, ["app/first", "external/sdk+canonical/components/plugins/include", "bazel-out/config/bin/external/sdk+canonical/components/plugins/include", "app/last"], esp_idf_component_includes(label, [generated, header], ["first", "include", "first", "last"], "includes"))
    asserts.equals(env, ["app", "shared"], esp_idf_component_includes(label, [], [".", "../shared"], "local_includes"))
    asserts.false(env, esp_idf_is_translation_unit(header))
    asserts.true(env, esp_idf_is_translation_unit(struct(extension = "S")))

    # Exercise real File paths, external repository mappings and filegroup flattening.
    projected = ctx.actions.declare_file("projected.py")
    ctx.actions.write(projected, "# Metadata-only generated File\n")
    source = ctx.files.sources[0]
    asserts.equals(env, [source.dirname, projected.dirname], esp_idf_component_includes(ctx.label, [projected] + ctx.files.sources, ["unit"], "includes"))
    asserts.equals(env, [ctx.file.external.dirname], esp_idf_component_includes(ctx.label, [ctx.file.external], ["lib"], "includes"))
    return unittest.end(env)

esp_idf_component_inputs_test = unittest.make(_esp_idf_component_inputs_impl, attrs = {
    "sources": attr.label(default = Label(":component_input_files"), allow_files = True),
    "external": attr.label(default = Label("@bazel_skylib//lib:paths"), allow_single_file = True),
})

def _esp_idf_release_impl(ctx):
    env = unittest.begin(ctx)
    asserts.equals(env, "v6.1", esp_idf_latest_release(["6.0.99", "6.1-beta9", "6.1-rc2", "6.1"]))
    asserts.equals(env, "v6.0.10", esp_idf_latest_release(["6.0.9", "6.0.10"]))
    asserts.true(env, bool(esp_idf_release_selection().error))
    asserts.equals(env, "v5.5", esp_idf_release_version("5.5").tag)
    for version in ["5.0", "5.1.7", "5.2.8", "5.3", "5.4", "5.5", "6.0", "6.1-beta10"]:
        parsed = esp_idf_release_version(version)
        asserts.equals(env, parsed.key, esp_idf_release_version("v" + version).key)
        asserts.equals(env, "v" + version, parsed.tag)
    asserts.equals(env, "v6.1-rc10", esp_idf_latest_release(["6.1-beta10", "6.1-rc9", "6.1-rc10"]))
    asserts.equals(env, "v5.5", esp_idf_release_selection("v5.5.0").version)
    asserts.equals(env, esp_idf_release_version("5.0").key, esp_idf_release_version("5.0.0").key)
    for version in [None, 5, "", "5.01", "5.0-beta0", "5.0-rc01", "5.0.0.1", "5.0+build", "5.0-unknown"]:
        asserts.true(env, bool(esp_idf_release_version(version).error))
    for version in ["4.4", "7.0", "master", "6.1-rc01"]:
        asserts.true(env, bool(esp_idf_release_version(version).error))
    asserts.true(env, bool(esp_idf_release_selection(version = "6.99").error))
    return unittest.end(env)

esp_idf_release_unit_test = unittest.make(_esp_idf_release_impl)

def _esp_idf_host_impl(ctx):
    env = unittest.begin(ctx)
    asserts.equals(env, "linux-amd64", esp_idf_detect_host("linux", "x86_64").name)
    asserts.equals(env, "macos-arm64", esp_idf_detect_host("mac os x", "aarch64").name)

    # The context offers no getenv: environment overrides must never be consulted.
    local = struct(os = struct(name = "linux", arch = "x86_64"))
    asserts.equals(env, "linux-amd64", esp_idf_current_host(local, "local").name)
    asserts.equals(env, "linux-armhf", esp_idf_current_host(local, "linux-armhf").name)
    for name in esp_idf_host_names():
        asserts.equals(env, name, esp_idf_host_platform(name).name)
    return unittest.end(env)

esp_idf_host_unit_test = unittest.make(_esp_idf_host_impl)

def _esp_idf_kconfig_fixture_impl(ctx):
    wifi = esp_idf_kconfig.equals("WIFI", True)
    ethernet = esp_idf_kconfig.equals("ETHERNET", True)
    conjunction = esp_idf_kconfig.all_of([wifi, ethernet])
    disjunction = esp_idf_kconfig.any_of([wifi, ethernet])
    programs = {
        "unconditional": [],
        "empty_all": [esp_idf_kconfig.all_of([])],
        "empty_any": [esp_idf_kconfig.any_of([])],
        "negated_empty_any": [esp_idf_kconfig.not_(esp_idf_kconfig.any_of([]))],
        "transport": [disjunction, esp_idf_kconfig.not_(esp_idf_kconfig.equals("RECOVERY", True))],
        "typed": [esp_idf_kconfig.equals("BOOL", False), esp_idf_kconfig.equals("NUMBER", 2), esp_idf_kconfig.equals("TEXT", "n")],
        "and": [conjunction],
        "or": [disjunction],
        "not": [esp_idf_kconfig.not_(ethernet)],
        "not_and": [esp_idf_kconfig.not_(conjunction)],
        "not_or": [esp_idf_kconfig.not_(disjunction)],
    }
    output = ctx.actions.declare_file(ctx.label.name + ".json")
    ctx.actions.write(output, json.encode({key: [json.decode(condition) for condition in conditions] for key, conditions in programs.items()}))
    return [DefaultInfo(files = depset([output]))]

esp_idf_kconfig_fixture = rule(implementation = _esp_idf_kconfig_fixture_impl)
