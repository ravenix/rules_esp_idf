"""ESP-IDF tool hosts, independent of ESP image target platforms."""

# SDK downloads/version recommendations remain exclusively in tools.json.
# This table only adapts upstream platform identifiers to Bazel and OS APIs.
# Origin: SDK idf_tools.py platform IDs, Bazel platforms and OS target triples.
# Rationale: Cross-system name adapter; SDK tools.json supplies downloads and versions.
_ESP_IDF_HOSTS = {
    "linux-amd64": ("linux", "x86_64", "x86_64-linux-gnu"),
    "linux-i686": ("linux", "x86_32", "i686-linux-gnu"),
    "linux-arm64": ("linux", "aarch64", "aarch64-linux-gnu"),
    "linux-armel": ("linux", "armv7", "arm-linux-gnueabi"),
    "linux-armhf": ("linux", "armv7", "arm-linux-gnueabihf"),
    "macos": ("osx", "x86_64", "x86_64-apple-darwin"),
    "macos-arm64": ("osx", "aarch64", "aarch64-apple-darwin"),
    "win32": ("windows", "x86_32", "i686-w64-mingw32"),
    "win64": ("windows", "x86_64", "x86_64-w64-mingw32"),
    "win-arm64": ("windows", "aarch64", "aarch64-w64-mingw32"),
}

# Origin: Bazel repository_os/JVM architecture aliases.
# Rationale: Identify ambiguous ARM32 reports; require explicit floating-point ABI selection.
_ESP_IDF_ARM32_ARCHES = ["arm", "arm32", "armv6l", "armv7l", "armv8l", "aarch32", "armhf", "armel"]

def esp_idf_host_names():
    """Return the canonical ESP-IDF tool host identifiers.

    Returns:
        The selected value or declared provider contract.
    """
    return sorted(_ESP_IDF_HOSTS)

def esp_idf_host_platform(name):
    """Describe an explicit canonical tools.json platform key.

    Args:
        name: Name of the target declared in the current package.

    Returns:
        The selected value or declared provider contract.
    """
    if name not in _ESP_IDF_HOSTS:
        fail("Unknown ESP-IDF tool host " + repr(name) + "; expected one of " + str(esp_idf_host_names()))
    os, cpu, system = _ESP_IDF_HOSTS[name]
    constraints = [str(Label("@platforms//os:" + os)), str(Label("@platforms//cpu:" + cpu))]
    if name in ["linux-armel", "linux-armhf"]:
        constraints.append(str(Label("//esp_idf/constraints:" + name)))

    # These are package compatibility floors, not a claim inferred from CPU.
    # Linux worker wheels target glibc >=2.28; macOS workers target >=11.0.
    # Explicit Bazel worker platforms must carry the matching floor constraints.
    if os == "linux":
        constraints.append(str(Label("//esp_idf/constraints:glibc_2_28")))
    elif os == "osx":
        constraints.append(str(Label("//esp_idf/constraints:macos_11")))
    arch = "arm64" if cpu == "aarch64" and os in ["windows", "osx"] else "i686" if cpu == "x86_32" else cpu
    if os == "windows":
        python_platform = ("i686" if cpu == "x86_32" else cpu) + "-pc-windows-msvc"
        wheel_platform = "win32" if cpu == "x86_32" else "win_" + ("amd64" if cpu == "x86_64" else arch)
        script_kind = "win-" + ("ia32" if cpu == "x86_32" else "amd64" if cpu == "x86_64" else "arm64")
    elif os == "osx":
        python_platform = system
        wheel_platform = "macosx_11_0_" + arch
        script_kind = "posix"
    else:
        python_platform = arch + "-manylinux_2_28" if cpu in ["x86_64", "aarch64"] else None
        wheel_platform = "manylinux_2_28_" + arch if python_platform else None
        script_kind = "posix"
    wheel_platforms = [wheel_platform] if wheel_platform else []
    if os == "linux" and wheel_platform:
        # Match the declared maximum glibc requirement, including compatible PEP
        # 600 tags and legacy aliases. The SDK host table contains no wheel names.
        # PEP 513: manylinux1 x86_64 has glibc 2.5; PEP 599 introduces
        # aarch64 at manylinux2014/glibc 2.17. 2.28 is our declared worker floor,
        # not host probing; PEP 600 defines compatibility with earlier minors.
        oldest = 5 if cpu == "x86_64" else 17
        wheel_platforms = ["manylinux_2_" + str(minor) + "_" + arch for minor in range(28, oldest - 1, -1)]
        wheel_platforms.append("manylinux2014_" + arch)
        if cpu == "x86_64":
            wheel_platforms += ["manylinux2010_" + arch, "manylinux1_" + arch]
    return struct(
        wheel_platforms = wheel_platforms,
        python_platform = python_platform,
        wheel_platform = wheel_platform,
        script_kind = script_kind,
        name = name,
        os = os,
        cpu = cpu,
        system = system,
        constraints = constraints,
        executable_suffix = ".exe" if os == "windows" else "",
        path_separator = ";" if os == "windows" else ":",
        null_device = "NUL" if os == "windows" else "/dev/null",
    )

def esp_idf_detect_host(os_name, arch):
    """Normalize Bazel's JVM OS/architecture without probing ambient tools.

    Args:
        os_name: Os name used by this declaration.
        arch: Arch used by this declaration.

    Returns:
        The selected value or declared provider contract.
    """
    os_name, arch = os_name.lower(), arch.lower()
    os = "linux" if os_name == "linux" else "macos" if os_name in ["mac os x", "darwin", "macos"] else "windows" if os_name.startswith("windows") else None
    cpu = "amd64" if arch in ["amd64", "x86_64", "x64"] else "arm64" if arch in ["aarch64", "arm64"] else "i686" if arch in ["x86", "i386", "i486", "i586", "i686"] else None
    if os == "linux" and arch in _ESP_IDF_ARM32_ARCHES:
        return struct(error = "Linux ARM32 requires explicit host = linux-armel or linux-armhf (repository_os does not identify the floating-point ABI)", name = None)
    if not os or not cpu:
        return struct(error = "Unknown ESP-IDF host OS/architecture: " + os_name + "/" + arch, name = None)
    if os == "linux":
        name = "linux-" + cpu
    elif os == "macos":
        name = {"amd64": "macos", "arm64": "macos-arm64"}.get(cpu)
    else:
        name = {"amd64": "win64", "i686": "win32", "arm64": "win-arm64"}[cpu]
    if name not in _ESP_IDF_HOSTS:
        return struct(error = "Unsupported ESP-IDF host OS/architecture: " + os_name + "/" + arch, name = None)
    return struct(error = None, name = name)

def esp_idf_current_host(ctx, explicit = ""):
    """Select a named host or the explicit local-machine policy.

    Args:
        ctx: Bazel rule, repository or module-extension context.
        explicit: Explicit used by this declaration.

    Returns:
        The selected value or declared provider contract.
    """
    if not explicit:
        fail('Explicit host or host = "local" policy is required')
    if explicit != "local":
        return esp_idf_host_platform(explicit)
    detected = esp_idf_detect_host(ctx.os.name, ctx.os.arch)
    if detected.error:
        fail(detected.error)
    return esp_idf_host_platform(detected.name)

def esp_idf_check_host(ctx, name):
    """Reject foreign tools before repository-phase process execution.

    Args:
        ctx: Bazel rule, repository or module-extension context.
        name: Name of the target declared in the current package.

    Returns:
        The selected value or declared provider contract.
    """
    selected = esp_idf_host_platform(name)
    detected = esp_idf_detect_host(ctx.os.name, ctx.os.arch)
    if detected.error:
        if selected.os == "linux" and selected.cpu == "armv7" and ctx.os.name.lower() == "linux" and ctx.os.arch.lower() in _ESP_IDF_ARM32_ARCHES:
            return selected
        fail(detected.error)
    if selected.name != detected.name:
        fail("ESP-IDF metadata import host is " + detected.name + ", but toolset requires " + name)
    return selected
