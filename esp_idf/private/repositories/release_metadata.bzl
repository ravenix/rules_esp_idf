"""Catalog-independent ESP-IDF version parsing and release descriptor reading."""

def esp_idf_release_version(value):
    """Parse an exact 5.x/6.x release, accepting an optional v prefix.

    Args:
        value: Exact ESP-IDF release, with two or three numeric fields and
            an optional beta/rc suffix and v prefix.

    Returns:
        Error or normalized numeric fields, upstream tag and precedence key.
    """
    if type(value) != "string":
        return struct(error = "Expected an ESP-IDF release string")
    tag = value if value.startswith("v") else "v" + value
    parts = tag[1:].split("-")
    numbers = parts[0].split(".")
    if len(parts) > 2 or len(numbers) not in [2, 3] or any([not number.isdigit() or str(int(number)) != number for number in numbers]):
        return struct(error = "Expected a release such as v6.1, v6.0.2 or v6.1-beta1")
    if numbers[0] not in ["5", "6"]:
        return struct(error = "Only ESP-IDF major versions 5 and 6 are supported")
    rank, sequence = 2, 0
    if len(parts) == 2:
        suffix = parts[1]
        prefix = "beta" if suffix.startswith("beta") else "rc"
        value = suffix[len(prefix):]
        if not suffix.startswith(prefix) or not value.isdigit() or int(value) < 1 or str(int(value)) != value:
            return struct(error = "Only beta and rc prerelease suffixes with a positive number are supported")
        rank, sequence = (0 if prefix == "beta" else 1), int(value)
    numbers = numbers + (["0"] if len(numbers) == 2 else [])
    return struct(error = None, tag = tag, series = ".".join(numbers[:2]), numbers = numbers, key = tuple([int(number) for number in numbers] + [rank, sequence]))

def esp_idf_release_numbers(numbers):
    """Validate numeric fields extracted from upstream CMake syntax."""
    return esp_idf_release_version(".".join(numbers))

def esp_idf_read_release(ctx, label):
    """Read a schema-checked release descriptor.

    Args:
        ctx: Bazel rule, repository or module-extension context.
        label: Label used by this declaration.

    Returns:
        The selected value or declared provider contract.
    """
    release = json.decode(ctx.read(label))
    if release.get("schema") != 1:
        fail("Unsupported ESP-IDF release descriptor: " + str(label))
    return release
