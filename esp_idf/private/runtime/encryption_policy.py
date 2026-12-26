"""Validate the public SDK plaintext encryption policy without operator secrets."""

def esp_idf_encryption_policy(data):
    policy = data.get("flash_encryption")
    if (not isinstance(policy, dict) or policy.get("schema") != 1 or policy.get("state") != "plaintext"
            or policy.get("mode") not in ("development", "release") or policy.get("scheme") not in ("aes-xts", "esp32")):
        raise ValueError("An explicit SDK plaintext flash-encryption package is required")
    offsets = policy.get("encrypt_offsets")
    if not isinstance(offsets, list) or not offsets or len(set(offsets)) != len(offsets) or not set(offsets).issubset(data["flash_files"]):
        raise ValueError("Invalid flash-encryption offset selection")
    if policy.get("key_source") not in ("efuses", "key-manager") or not isinstance(policy.get("key_bytes"), list) or not policy["key_bytes"] or any(type(size) is not int or size not in (16, 24, 32, 64) for size in policy["key_bytes"]):
        raise ValueError("Missing SDK flash-encryption key encoding")
    limits = policy.get("limits")
    if not isinstance(limits, dict) or set(limits) != set(data["flash_files"]) or any(type(value) is not int or value <= 0 for value in limits.values()):
        raise ValueError("Missing checked flash-encryption region bounds")
    # SHA-256 hexdigests have 64 lower-case hexadecimal characters.
    digests = policy.get("sha256")
    if not isinstance(digests, dict) or set(digests) != set(data["flash_files"]) or any(not isinstance(value, str) or len(value) != 64 or any(character not in "0123456789abcdef" for character in value) for value in digests.values()):
        raise ValueError("Missing checked flash-encryption payload hashes")
    return policy
