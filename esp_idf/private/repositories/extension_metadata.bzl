"""Bzlmod import diagnostics without turning optional facades into mandatory imports."""

def esp_idf_extension_metadata(ctx, *, reproducible, tags = "", optional_imports = False):
    """Describe public named repositories and preserve development-only imports.

    Args:
        ctx: Module extension context.
        reproducible: Whether repository specifications depend only on tracked inputs.
        tags: Tag class whose names identify the public repositories.
        optional_imports: Preserve independently importable optional repositories.

    Returns:
        Bazel extension metadata with direct/dev diagnostics where complete.
    """
    if optional_imports:
        # SDK source/constraints facades and bootstrap inspection targets can be
        # imported independently. An incomplete expected-import list would make
        # bazel mod tidy remove valid optional use_repo entries.
        return ctx.extension_metadata(reproducible = reproducible)
    direct, dev = [], []
    for module in ctx.modules:
        if module.is_root:
            for tag in getattr(module.tags, tags):
                (dev if ctx.is_dev_dependency(tag) else direct).append(tag.name)
    return ctx.extension_metadata(reproducible = reproducible, root_module_direct_deps = sorted(direct), root_module_direct_dev_deps = sorted(dev))
