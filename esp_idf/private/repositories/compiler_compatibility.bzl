"""Compiler compatibility, independent of physical archives and host inventory."""

def esp_idf_compiler_family(request):
    """Validate the selected archive and return a canonical semantic family.

    Args:
        request: Validated toolset request including reviewed archive provenance.

    Returns:
        The selected value or declared provider contract.
    """
    family = request.get("compiler_family")
    if not family:
        return None
    tool = request["tools"][request["compiler"]]
    inventory = request.get("compiler_inventory", family.get("downloads", {}))
    download_host = tool.get("download_host", request["host"])
    manifest = json.decode(request["manifest_content"])
    records = [version for compiler in manifest.get("tools", []) if compiler["name"] == request["compiler"] for version in compiler["versions"] if version["name"] == tool["version"]]
    if len(records) != 1:
        fail("Managed compiler requires one reviewed manifest version")
    reviewed = records[0].get(download_host, {}).get("sha256", "").lower()
    if not reviewed or inventory.get(download_host, "").lower() != reviewed or tool["sha256"].lower() != reviewed:
        fail("Selected compiler archive does not match its reviewed host inventory")
    if family["compiler"] != request["compiler"] or family["version"] != tool["version"] or family["triple"] != request["triple"]:
        fail("Selected compiler does not match its semantic family")
    return dict(compiler = family["compiler"], version = family["version"], triple = family["triple"], cpu = request["cpu"], abi = request["abi"])

def esp_idf_compiler_contract(family, metadata):
    """Construct the complete checked target contract from inspected payloads.

    Args:
        family: Family used by this declaration.
        metadata: Metadata used by this declaration.

    Returns:
        The selected value or declared provider contract.
    """
    return dict(family = family, gcc_version = metadata["gcc_version"], sysroot_triple = metadata["sysroot_triple"], libc = metadata["libc"], target_digest = metadata.get("target_digest"))

def esp_idf_contract_key(contract):
    """Shorten a contract name; callers must check collisions on the full value.

    Args:
        contract: Contract used by this declaration.

    Returns:
        The selected value or declared provider contract.
    """
    return "compiler_" + str(hash(json.encode(contract))).replace("-", "n")
