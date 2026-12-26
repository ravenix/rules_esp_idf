"""Selection and catalog assertions executed during query repository setup."""

# Tests exercise the actual internal contracts.
# buildifier: disable=bzl-visibility
load("//esp_idf/private/repositories:release_catalog.bzl", "ESP_IDF_CONSTRAINTS", "ESP_IDF_RELEASES")

# Tests exercise the actual internal contracts.
# buildifier: disable=bzl-visibility
load("//esp_idf/private/repositories:releases.bzl", "esp_idf_latest_release", "esp_idf_release_download", "esp_idf_release_selection", "esp_idf_release_version")

def _esp_idf_impl(ctx):
    for versions, expected in [
        (["6.0.9", "6.0.10"], "v6.0.10"),
        (["6.1-beta9", "6.1-beta10", "6.1-rc1"], "v6.1-rc1"),
        (["6.1-beta1", "6.1-rc2", "6.1"], "v6.1"),
        (["6.1", "6.1.0", "6.1.1"], "v6.1.1"),
        (["6.0.99", "6.1-beta1"], "v6.1-beta1"),
        (["6.9", "6.10"], "v6.10"),
    ]:
        if esp_idf_latest_release(versions) != expected:
            fail("Incorrect version ordering: " + str(versions))
    for version in ["v4.4", "7.0", "6.1-beta0", "6.1-rc01", "6.1-rc", "6.1.0.0", "master", "latest"]:
        if not esp_idf_release_version(version).error:
            fail("Accepted invalid release: " + version)
    sdk, constraints = Label("//:Kconfig"), Label("//:constraints.txt")
    for version, source, limits, error in [
        ("", sdk, None, "together"),
        ("", None, constraints, "together"),
        ("6.0.2", sdk, constraints, "mutually exclusive"),
        ("", Label("//:wrong"), constraints, "Kconfig"),
        ("6.99", None, None, "available:"),
        ("4.4", None, None, "major versions 5 and 6"),
    ]:
        selected = esp_idf_release_selection(version, source, limits)
        if not selected.error or error not in selected.error:
            fail("Selection should fail: " + str(selected))
    local = esp_idf_release_selection(sdk = sdk, constraints = constraints)
    if local.error or not local.local or local.version != None:
        fail("Incorrect local selection")
    default = esp_idf_release_selection()
    if not default.error or "Explicit SDK version" not in default.error:
        fail("Missing release selection must fail")
    for version in ["6.1.1", "v6.1.1"]:
        patch = esp_idf_release_selection(version)
        if patch.error or patch.local or patch.version != "v6.1.1":
            fail("Patch release must retain its exact identity: " + version)
    if esp_idf_release_download("6.1.1").constraints_url != ESP_IDF_CONSTRAINTS["6.1"].url:
        fail("Patch release must select its own major/minor constraints series")
    catalog = {}
    keys = {}
    for version in ESP_IDF_RELEASES:
        parsed = esp_idf_release_version(version)
        if parsed.key in keys:
            fail("Duplicate numeric release identity: " + version)
        keys[parsed.key] = True
        if parsed.series not in ESP_IDF_CONSTRAINTS:
            fail("Missing constraints: " + parsed.series)
        python = ESP_IDF_CONSTRAINTS[parsed.series]
        if not python.python_version:
            fail("Missing explicit catalog Python version: " + parsed.series)
        entry = esp_idf_release_download(version)
        selected = esp_idf_release_selection(version[1:])
        if selected.error or selected.local or selected.version != version:
            fail("Catalog release not selectable: " + version)
        catalog[version] = dict(
            url = entry.url,
            integrity = entry.integrity,
            constraints_url = entry.constraints_url,
        )
    ctx.file("catalog.json", json.encode(catalog))
    ctx.file("BUILD.bazel", 'exports_files(["catalog.json"])\n')

esp_idf_release_tests = repository_rule(implementation = _esp_idf_impl)
