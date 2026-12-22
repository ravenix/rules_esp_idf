"""Shared mechanical source inventories and logical file-label bindings."""

def esp_idf_source_inventory(root, respect_packages = True):
    """Inventory the explicitly declared tree, without selecting action inputs.

    Args:
        root: Declared source directory.
        respect_packages: Keep existing subpackage boundaries for in-place exports.

    Returns:
        Sorted relative source filenames, excluding repository metadata.
    """
    pending, files = [(root, [])], []
    excluded = ["BUILD", "BUILD.bazel", "REPO.bazel", "MODULE.bazel", "MODULE.bazel.lock", "WORKSPACE", "WORKSPACE.bazel", ".git", "__pycache__"]

    # Starlark has no while; one million directory visits is an explicit module
    # work budget, not an inferred SDK size. Never return a truncated inventory.
    for _ in range(1000000):
        if not pending:
            break
        directory, ancestors = pending.pop()
        entries = directory.readdir()

        # Keep the same package boundary as Bazel's former root exports glob.
        if respect_packages and directory != root and any([entry.basename in ["BUILD", "BUILD.bazel"] for entry in entries]):
            continue
        for entry in entries:
            if entry.basename in excluded:
                continue
            if entry.is_dir:
                if str(entry.realpath) in ancestors + [str(directory.realpath)]:
                    fail("Cyclic declared source directory: " + str(entry))
                pending.append((entry, ancestors + [str(directory.realpath)]))
            elif entry.exists:
                files.append(str(entry)[len(str(root)) + 1:])
    if pending:
        fail("Declared source inventory exceeds supported size")
    return sorted(depset(files).to_list())

def esp_idf_export_sources(ctx, files = None, additional_files = [], inventory = False):
    """Write mechanical file exports, independently of CMake and SDK selection.

    Args:
        ctx: Source repository context.
        files: Optional already collected relative source filenames.
        additional_files: Repository-owned generated metadata exports.
        inventory: Export the completed inventory for metadata-only facades.
    """
    if files == None:
        files = esp_idf_source_inventory(ctx.path("."))
    if inventory:
        ctx.file("source_inventory.json", json.encode(files) + "\n", executable = False)
        additional_files = additional_files + ["source_inventory.json"]
    ctx.file("BUILD.bazel", 'package(default_visibility = ["//visibility:public"])\nexports_files(' + repr(sorted(depset(files + additional_files).to_list())) + ")\nfilegroup(name=\"sources\", srcs=" + repr(files) + ")\n", executable = False)
