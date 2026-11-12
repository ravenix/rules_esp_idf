"""Explicit publication layout for the standalone Wi-Fi/debug profile."""

def _esp_idf_example_partitions_impl(ctx):
    output = ctx.actions.declare_file(ctx.label.name + "/partitions.csv")
    ctx.actions.expand_template(
        template = ctx.file.src,
        output = output,
        substitutions = {"1M,": "0x140000,"},
    )
    return [DefaultInfo(files = depset([output]))]

esp_idf_example_partitions = rule(
    implementation = _esp_idf_example_partitions_impl,
    attrs = {"src": attr.label(mandatory = True, allow_single_file = True)},
)
