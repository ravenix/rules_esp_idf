"""Read the selected SDK's native target description without a chip catalog."""

load("//esp_idf/private/repositories:tools_manifest.bzl", "esp_idf_compiler_for_target")

def esp_idf_read_target(ctx, source, chip):
    """Read the selected chip and compiler requirements from SDK-owned metadata.

    Args:
        ctx: Bazel rule, repository or module-extension context.
        source: Source used by this declaration.
        chip: Chip used by this declaration.

    Returns:
        The selected value or declared provider contract.
    """
    if not chip or any([char not in "abcdefghijklmnopqrstuvwxyz0123456789" for char in chip.elems()]):
        fail("Invalid ESP-IDF chip: " + chip)
    sdk = ctx.path(source).dirname
    toolchain = sdk.get_child("tools", "cmake", "toolchain-" + chip + ".cmake")
    if not toolchain.exists or not sdk.get_child("components", "soc", chip).exists:
        fail("Selected SDK has no native ESP target: " + chip)
    text = ctx.read(toolchain)
    prefixes = []
    for line in text.splitlines():
        line = line.strip()
        for variable, suffix in [("_CMAKE_TOOLCHAIN_PREFIX", "-"), ("CMAKE_C_COMPILER", "-gcc")]:
            marker = "set(" + variable + " "
            if line.startswith(marker):
                value = line[len(marker):].split(")")[0].strip().strip('"')
                if value.endswith(suffix):
                    prefixes.append(value[:-len(suffix)])
    if not prefixes or len(depset(prefixes).to_list()) != 1:
        fail("Cannot determine GCC prefix from SDK toolchain: " + str(toolchain))
    triple = prefixes[0]
    if triple.startswith("riscv32-"):
        cpu, abi = "riscv32", "ilp32"
    elif triple.startswith("xtensa-"):
        cpu, abi = "xtensa", "windowed"
    else:
        fail("Unsupported ESP compiler architecture: " + triple)
    manifest = sdk.get_child("tools", "tools.json")
    compiler = esp_idf_compiler_for_target(json.decode(ctx.read(manifest)), chip, triple)
    if compiler.error:
        fail(compiler.error)
    return struct(triple = triple, compiler = compiler.name, cpu = cpu, abi = abi)
