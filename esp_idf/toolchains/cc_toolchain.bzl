"""Espressif GCC toolchain; instantiated in the downloaded compiler repository."""

load("@rules_cc//cc:action_names.bzl", "ACTION_NAMES")
load("@rules_cc//cc:cc_toolchain_config_lib.bzl", "feature", "flag_group", "flag_set", "tool_path", "with_feature_set")
load("@rules_cc//cc/common:cc_common.bzl", "cc_common")
load("@rules_cc//cc/toolchains:cc_toolchain.bzl", "cc_toolchain")
load("//esp_idf/private/repositories:host_platforms.bzl", "esp_idf_host_platform")
load("//esp_idf/toolchains:settings.bzl", "ESP_IDF_C_FLAGS", "ESP_IDF_LIBC", "ESP_IDF_MACHINE_FLAGS", "EspIdfMachineSettingInfo")

# Origin: rules_cc cc/action_names.bzl ACTION_NAMES.
# Rationale: Apply toolchain features to the four supported source compilation actions.
_ESP_IDF_COMPILE = [
    ACTION_NAMES.c_compile,
    ACTION_NAMES.cpp_compile,
    ACTION_NAMES.assemble,
    ACTION_NAMES.preprocess_assemble,
]

def _esp_idf_config_impl(ctx):
    triple = ctx.attr.triple
    host = esp_idf_host_platform(ctx.attr.host)
    target_flags = ctx.attr._machine_flags[EspIdfMachineSettingInfo].value or ctx.attr.target_flags
    c_flags = ctx.attr._c_flags[EspIdfMachineSettingInfo].value or ctx.attr.c_flags
    libc = ctx.attr._libc[EspIdfMachineSettingInfo].value or ctx.attr.libc
    version = ctx.attr.version
    sysroot_triple = ctx.attr.sysroot_triple
    prefix = ctx.attr.distribution + "/bin/" + triple + "-"

    # Repository-owned identity/status is part of the explicit provenance contract.
    # buildifier: disable=canonical-repository
    root = "%package(@@" + ctx.label.workspace_name + "//" + ctx.label.package + ")%/" + ctx.attr.distribution + "/"
    return cc_common.create_cc_toolchain_config_info(
        ctx = ctx,
        toolchain_identifier = triple + "-" + version,
        host_system_name = host.system,
        target_system_name = triple,
        target_cpu = ctx.attr.cpu,
        target_libc = libc,
        compiler = "gcc",
        abi_version = _esp_idf_abi(target_flags, ctx.attr.abi),
        abi_libc_version = libc,
        tool_paths = [tool_path(name = name, path = prefix + executable + host.executable_suffix) for name, executable in {
            "gcc": "gcc",
            "ld": "ld",
            "ar": "ar",
            "cpp": "cpp",
            "gcov": "gcov",
            "nm": "nm",
            "objdump": "objdump",
            "strip": "strip",
        }.items()],
        cxx_builtin_include_directories = [
            root + "lib/gcc/" + sysroot_triple + "/" + version + "/include",
            root + "lib/gcc/" + sysroot_triple + "/" + version + "/include-fixed",
            root + sysroot_triple + "/include",
            root + sysroot_triple + "/include/c++/" + version,
            root + sysroot_triple + "/include/c++/" + version + "/" + sysroot_triple,
            root + sysroot_triple + "/include/c++/" + version + "/backward",
            root + "picolibc/include",
            root + "picolibc/" + sysroot_triple + "/include/c++/" + version,
            root + "picolibc/" + sysroot_triple + "/include/c++/" + version + "/" + sysroot_triple,
            root + "picolibc/" + sysroot_triple + "/include/c++/" + version + "/backward",
        ],
        features = [
            feature(name = "fastbuild"),
            feature(name = "dbg"),
            feature(name = "opt"),
            feature(
                name = "target_flags",
                enabled = True,
                flag_sets = [flag_set(
                    actions = _ESP_IDF_COMPILE + [ACTION_NAMES.cpp_link_executable, ACTION_NAMES.cpp_link_dynamic_library, ACTION_NAMES.cpp_link_nodeps_dynamic_library],
                    flag_groups = [flag_group(flags = target_flags)],
                )] if target_flags else [],
            ),
            feature(
                name = "library_compile_options",
                enabled = True,
                flag_sets = [flag_set(
                    actions = _ESP_IDF_COMPILE,
                    flag_groups = [flag_group(flags = ["-ffunction-sections", "-fdata-sections"])],
                )] + [flag_set(
                    actions = _ESP_IDF_COMPILE,
                    with_features = [with_feature_set(features = [mode])],
                    flag_groups = [flag_group(flags = flags)],
                ) for mode, flags in {"fastbuild": ["-Og"], "dbg": ["-O0", "-g"], "opt": ["-O2"]}.items()],
            ),
            feature(
                name = "c_language_options",
                enabled = True,
                flag_sets = [flag_set(
                    actions = [ACTION_NAMES.c_compile],
                    flag_groups = [flag_group(flags = c_flags)],
                )] if c_flags else [],
            ),
            feature(
                name = "dependency_file",
                enabled = True,
                flag_sets = [flag_set(actions = _ESP_IDF_COMPILE, flag_groups = [flag_group(
                    flags = ["-MD", "-MF", "%{dependency_file}"],
                    expand_if_available = "dependency_file",
                )])],
            ),
            feature(
                name = "reproducible_build",
                enabled = True,
                flag_sets = [flag_set(actions = _ESP_IDF_COMPILE, flag_groups = [flag_group(flags = [
                    "-Wno-builtin-macro-redefined",
                    "-D__DATE__=\"redacted\"",
                    "-D__TIME__=\"redacted\"",
                    "-D__TIMESTAMP__=\"redacted\"",
                    "-no-canonical-prefixes",
                    # GCC must retain execroot-relative system header paths in .d files.
                    "-fno-canonical-system-headers",
                    # Canonical prefix-map comparisons were introduced in GCC 13.
                ] + (["-fcanon-prefix-map"] if int(version.split(".")[0]) >= 13 else []) + [
                    "-ffile-prefix-map=.=.",
                    "-ffile-prefix-map=" + ctx.label.workspace_root + "/" + (ctx.label.package + "/" if ctx.label.package else "") + ctx.attr.distribution + "=/TOOLCHAIN",
                ])])],
            ),
        ],
    )

esp_idf_cc_toolchain_config = rule(implementation = _esp_idf_config_impl, attrs = dict({name: attr.string(mandatory = True) for name in ["triple", "version", "cpu", "abi", "distribution", "sysroot_triple", "host"]}, libc = attr.string(default = "newlib", doc = "Selected target C library; incompatible selections remain isolated."), target_flags = attr.string_list(), c_flags = attr.string_list(doc = "CMake-derived C dialect options."), _machine_flags = attr.label(default = ESP_IDF_MACHINE_FLAGS), _c_flags = attr.label(default = ESP_IDF_C_FLAGS), _libc = attr.label(default = ESP_IDF_LIBC)))

def esp_idf_cc_toolchain(name, triple, version, cpu, abi, host, target_flags = [], c_flags = [], distribution = None, files = None, sysroot_triple = None, libc = "newlib"):
    """Declare the native C/C++ toolchain for an inspected compiler distribution.

    Args:
        name: Name of the target declared in the current package.
        triple: Triple used by this declaration.
        version: Version used by this declaration.
        cpu: Cpu used by this declaration.
        abi: Abi used by this declaration.
        host: Host used by this declaration.
        target_flags: Target flags used by this declaration.
        c_flags: C flags used by this declaration.
        distribution: Distribution used by this declaration.
        files: Files used by this declaration.
        sysroot_triple: Sysroot triple used by this declaration.
        libc: Libc used by this declaration.
    """
    distribution = distribution or triple
    config = name + "_config"
    if files == None:
        native.exports_files(native.glob([distribution + "/bin/*"]))
        native.filegroup(name = "all_files", srcs = native.glob([distribution + "/**"]), visibility = ["//visibility:public"])
        files = ":all_files"
    esp_idf_cc_toolchain_config(name = config, triple = triple, distribution = distribution, sysroot_triple = sysroot_triple or triple, version = version, cpu = cpu, abi = abi, libc = libc, host = host, target_flags = target_flags, c_flags = c_flags)
    cc_toolchain(name = name, toolchain_identifier = triple + "-" + version, toolchain_config = ":" + config, all_files = files, ar_files = files, as_files = files, compiler_files = files, dwp_files = files, linker_files = files, objcopy_files = files, strip_files = files, supports_param_files = 1)

def _esp_idf_abi(flags, fallback):
    values = [flag.split("=", 1)[1] for flag in flags if flag.startswith("-mabi=")]
    return values[-1] if values else fallback

# Canonical package-owned names are independent of consumer publication names.
# buildifier: disable=unnamed-macro
def esp_idf_compiler_distribution(descriptor):
    """Declare complete compiler inputs once, without any SDK-model dependency.

    Args:
        descriptor: Inspected distribution metadata and complete compiler provenance.
    """
    distribution = descriptor["distribution"]
    native.exports_files(native.glob([distribution + "/bin/*"]))
    native.filegroup(name = "all_files", srcs = native.glob([distribution + "/**"]), visibility = ["//visibility:public"])
    for triple in descriptor["triples"]:
        if triple.startswith("riscv32-"):
            cpu, abi = "riscv32", "ilp32"
        elif triple.startswith("xtensa-"):
            cpu, abi = "xtensa", "windowed"
        else:
            fail("Unsupported native GCC prefix: " + triple)
        native.constraint_value(name = "compiler_" + triple, constraint_setting = str(Label("//esp_idf/constraints:esp_toolset")))
        esp_idf_cc_toolchain(name = "cc_" + triple, triple = triple, distribution = distribution, sysroot_triple = descriptor["sysroot_triple"], version = descriptor["gcc_version"], cpu = cpu, abi = abi, libc = descriptor["libc"], files = ":all_files", host = descriptor["host"])
