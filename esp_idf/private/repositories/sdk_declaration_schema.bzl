"""Pure SDK/host declaration protocol; no SDK discovery or host resolution."""

def esp_idf_sdk_declarations_decode(content):
    """Validate and canonicalize the internal declaration-only SDK bridge.

    Args:
        content: JSON containing schema 1 SDK anchors and host sets.

    Returns:
        Canonical declarations without reading any referenced repository.
    """
    value = json.decode(content)
    if type(value) != "dict" or type(value.get("schema")) != "int" or value.get("schema") != 1 or sorted(value.keys()) != ["schema", "sdks"]:
        fail("Unsupported SDK declarations")
    if type(value["sdks"]) != "list":
        fail("SDK declarations require an sdks list")
    entries = {}
    for entry in value["sdks"]:
        if type(entry) != "dict" or sorted(entry.keys()) != ["hosts", "sdk"]:
            fail("SDK declaration requires exactly sdk and hosts")
        sdk, hosts = entry["sdk"], entry["hosts"]
        if type(sdk) != "string" or not sdk.startswith("@") or "//" not in sdk:
            fail("SDK declaration requires a direct SDK label")
        label = Label(sdk)
        if label.package or label.name != "sdk":
            fail("SDK declaration requires a direct @<sdk>//:sdk anchor")
        if sdk in entries:
            fail("Duplicate SDK declaration: " + sdk)
        if type(hosts) != "list" or any([type(host) != "string" or not host for host in hosts]):
            fail("SDK declaration hosts must be nonempty strings")
        if len({host: True for host in hosts}) != len(hosts):
            fail("Duplicate SDK execution host: " + sdk)
        entries[sdk] = dict(sdk = sdk, hosts = sorted(hosts))
    return dict(schema = 1, sdks = [entries[sdk] for sdk in sorted(entries)])
