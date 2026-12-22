"""Phase-safe access to one SDK's private, versioned metadata contract.

MODULE consumers pass the direct :sdk anchor. Repository mapping is resolved by
Label before deriving the fixed metadata file; no BUILD target is evaluated.
"""

# Origin: sdk_metadata.bzl writer and esp_idf_read_sdk_metadata reader.
# Rationale: Internal descriptor path shared by extraction/facade; no SDK content discovery.
ESP_IDF_SDK_METADATA_FILE = "_metadata/sdk.json"

def esp_idf_sdk_metadata_label(sdk):
    """Return the private descriptor label belonging to a direct SDK anchor.

    Args:
        sdk: Direct SDK :sdk label, resolved in the caller's repository mapping.

    Returns:
        File label in the same repository, without reading or materializing it.
    """
    if sdk.package or sdk.name != "sdk":
        fail("Expected a direct SDK repository anchor @<sdk>//:sdk: " + str(sdk))
    return sdk.same_package_label(ESP_IDF_SDK_METADATA_FILE)

def esp_idf_read_sdk(ctx, sdk):
    """Read and validate SDK metadata through its public semantic anchor.

    Args:
        ctx: Repository or module-extension context.
        sdk: Direct SDK :sdk label; arbitrary BUILD aliases cannot be followed.

    Returns:
        Descriptor label and static metadata, without reading runtime or locks.
    """
    label = esp_idf_sdk_metadata_label(sdk)
    metadata = json.decode(ctx.read(label))
    if metadata.get("schema") != 1 or metadata.get("kind") != "esp_idf_sdk":
        fail("Unsupported ESP-IDF SDK descriptor: " + str(label))
    if metadata.get("identity") != str(sdk):
        fail("ESP-IDF SDK descriptor identity differs from its anchor: " + str(sdk))
    for field in ["version", "series", "source", "manifest", "requirements", "constraints", "runtime", "python_metadata"]:
        if not metadata.get(field):
            fail("ESP-IDF SDK descriptor is missing " + field + ": " + str(label))
    return struct(label = label, metadata = metadata)
