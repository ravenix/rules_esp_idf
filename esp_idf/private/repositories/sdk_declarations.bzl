"""Declaration-only bridge from public SDK selection to internal capabilities."""

load(":sdk_declaration_schema.bzl", "esp_idf_sdk_declarations_decode")

def _esp_idf_declarations_impl(ctx):
    # Do not read SDK descriptors here: a source query must not initialize tools.
    entries = [dict(sdk = str(label), hosts = json.decode(hosts)) for label, hosts in sorted(ctx.attr.sdks.items(), key = _esp_idf_sdk_label)]
    ctx.file("sdks.json", json.encode(esp_idf_sdk_declarations_decode(json.encode(dict(schema = 1, sdks = entries)))) + "\n", executable = False)
    ctx.file("BUILD.bazel", 'exports_files(["sdks.json"], visibility=["//visibility:public"])\n')
    return ctx.repo_metadata(reproducible = True)

def _esp_idf_sdk_label(item):
    return str(item[0])

esp_idf_sdk_declarations = repository_rule(implementation = _esp_idf_declarations_impl, attrs = {
    "sdks": attr.label_keyed_string_dict(),
})
