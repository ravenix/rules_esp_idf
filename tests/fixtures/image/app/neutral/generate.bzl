"""Portable source generator for the ordinary generated-library fixture."""

def _esp_idf_fixture_generate_impl(ctx):
    output = ctx.actions.declare_file("neutral_generated.c")
    ctx.actions.expand_template(
        template = ctx.file.src,
        output = output,
        substitutions = {},
    )
    return [DefaultInfo(files = depset([output]))]

esp_idf_fixture_generate = rule(
    implementation = _esp_idf_fixture_generate_impl,
    attrs = {"src": attr.label(mandatory = True, allow_single_file = True)},
)
