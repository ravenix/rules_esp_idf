"""SDK source repositories with explicit inputs, independent of the release catalog."""

load("//esp_idf/private/repositories:release_metadata.bzl", "esp_idf_release_numbers", "esp_idf_release_version")
load(":source_files.bzl", "esp_idf_export_sources")

def _esp_idf_sdk_numbers(ctx, root):
    path = root.get_child("tools", "cmake", "version.cmake")
    if not path.exists or path.is_dir:
        fail("SDK is missing tools/cmake/version.cmake")
    words = ctx.read(path).replace("(", " ").replace(")", " ").replace("\n", " ").replace("\t", " ").split(" ")
    words = [word for word in words if word]
    numbers = []
    for key in ["MAJOR", "MINOR", "PATCH"]:
        token = "IDF_VERSION_" + key
        if token not in words or words.index(token) + 1 >= len(words) or not words[words.index(token) + 1].isdigit():
            fail("SDK has invalid version metadata: " + token)
        numbers.append(str(int(words[words.index(token) + 1])))
    parsed = esp_idf_release_numbers(numbers)
    if parsed.error:
        fail(parsed.error)
    return parsed.numbers

def _esp_idf_write_release(ctx, version, **provenance):
    esp_idf_export_sources(ctx, additional_files = ["release.json"], inventory = True)
    ctx.file("release.json", json.encode_indent(dict(
        schema = 1,
        version = version,
        series = ".".join(_esp_idf_sdk_numbers(ctx, ctx.path("."))[:2]),
        constraints = str(ctx.attr.constraints),
        # buildifier: disable=canonical-repository
        source = "@@" + ctx.name + "//:Kconfig",
        # buildifier: disable=canonical-repository
        manifest = "@@" + ctx.name + "//:tools/tools.json",
        # buildifier: disable=canonical-repository
        requirements = "@@" + ctx.name + "//:tools/requirements/requirements.core.txt",
        **provenance
    )) + "\n", executable = False)

def _esp_idf_sdk_impl(ctx):
    parsed = esp_idf_release_version(ctx.attr.version)
    ctx.download_and_extract(url = ctx.attr.url, integrity = ctx.attr.integrity, stripPrefix = "esp-idf-" + parsed.tag)
    if _esp_idf_sdk_numbers(ctx, ctx.path(".")) != parsed.numbers:
        fail("Downloaded SDK version metadata differs from requested release " + parsed.tag)
    ctx.file("version.txt", parsed.tag + "\n", executable = False)
    _esp_idf_write_release(ctx, parsed.tag, origin = "catalog", url = ctx.attr.url, integrity = ctx.attr.integrity)
    return ctx.repo_metadata(reproducible = True)

# Origin: release_repositories.bzl extraction/descriptor rules.
# Rationale: Shared declared provenance fields; no moving selection in physical extraction.
_ESP_IDF_COMMON_ATTRS = {
    "constraints": attr.label(mandatory = True, allow_single_file = True, doc = "Matching SDK Python constraints or semantic target constraints."),
}

esp_idf_sdk_repository = repository_rule(
    implementation = _esp_idf_sdk_impl,
    attrs = dict(_ESP_IDF_COMMON_ATTRS, **{
        "version": attr.string(mandatory = True, doc = "Selected SDK release version."),
        "url": attr.string(mandatory = True, doc = "Reviewed source archive URL."),
        "integrity": attr.string(mandatory = True, doc = "Reviewed archive integrity in Subresource Integrity format."),
    }),
)

def _esp_idf_local_sdk_impl(ctx):
    anchor = ctx.path(ctx.attr.sdk)
    if anchor.basename != "Kconfig" or not anchor.exists or anchor.is_dir:
        fail("SDK label must point to the existing Kconfig file in the SDK root")
    root = anchor.dirname.realpath
    ctx.watch_tree(root)
    numbers = _esp_idf_sdk_numbers(ctx, root)
    for relative in ["tools/tools.json", "tools/requirements/requirements.core.txt", "tools/cmake/project.cmake"]:
        path = root.get_child(relative)
        if not path.exists or path.is_dir:
            fail("SDK is missing file " + relative)
    if not root.get_child("components").is_dir:
        fail("SDK is missing components directory")
    constraints = ctx.path(ctx.attr.constraints)
    if not constraints.exists or constraints.is_dir:
        fail("Constraints label must point to an existing file")
    ctx.read(constraints)
    version = "v" + ".".join(numbers) + "-local"
    version_file = root.get_child("version.txt")
    if version_file.exists:
        candidate = esp_idf_release_version(ctx.read(version_file).strip())
        if not candidate.error:
            if candidate.numbers != numbers:
                fail("Local SDK version.txt differs from tools/cmake/version.cmake")
            version = candidate.tag
    for child in root.readdir():
        if child.basename not in ["BUILD", "BUILD.bazel", "MODULE.bazel", "MODULE.bazel.lock", "WORKSPACE", "WORKSPACE.bazel", "REPO.bazel", "release.json", "version.txt", ".git"]:
            if child.basename == "tools":
                # Upstream compares realpath(IDF_PATH/tools/cmake) with the
                # toolchain file's parent. A symlinked directory makes it write
                # response files into the checkout instead of the build tree.
                ctx.file("tools/cmake/.directory", "", executable = False)
                ctx.delete("tools/cmake/.directory")
                for tool in child.readdir():
                    if tool.basename == "cmake":
                        for entry in tool.readdir():
                            ctx.symlink(entry, "tools/cmake/" + entry.basename)
                    else:
                        ctx.symlink(tool, "tools/" + tool.basename)
            else:
                ctx.symlink(child, child.basename)

    # Preserve custom upstream revision metadata without changing the checkout.
    if version_file.exists:
        ctx.symlink(version_file, "version.txt")
    else:
        ctx.file("version.txt", version + "\n", executable = False)
    _esp_idf_write_release(ctx, version, origin = "labels", sdk_label = str(ctx.attr.sdk), constraints_label = str(ctx.attr.constraints_source))
    return ctx.repo_metadata(reproducible = False)

esp_idf_local_sdk_repository = repository_rule(
    implementation = _esp_idf_local_sdk_impl,
    local = True,
    attrs = dict(_ESP_IDF_COMMON_ATTRS, sdk = attr.label(mandatory = True, allow_single_file = True, doc = "Owning SDK instance or provider target."), constraints_source = attr.label(mandatory = True, allow_single_file = True)),
)
