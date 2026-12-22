"""Native source classification and declared-File include directory projection."""

load("@bazel_skylib//lib:paths.bzl", "paths")

# Origin: Supported GCC C/C++/assembler suffixes and component rule API.
# Rationale: Classify declared translation units only; headers/textual inputs retain arbitrary suffixes.
_ESP_IDF_TRANSLATION_EXTENSIONS = ["c", "cc", "cpp", "cxx", "s", "S"]

def esp_idf_cmake_resources(label, targets, project = None):
    """Index declared Files by stable logical project path, preserving provenance.

    Args:
        label: Project declaration owner.
        targets: Additional file/filegroup targets.
        project: Optional imported project anchor.

    Returns:
        File-keyed path/provenance records; no filename inference or aliases.
    """
    result = {}
    destinations = {item.path: file for file, item in result.items()}
    for target in targets:
        for file in target[DefaultInfo].files.to_list():
            if file.is_directory:
                fail("Additional CMake inputs require regular Files: " + str(target.label))
            if file in result:
                continue
            relative = file.short_path
            if relative.startswith("../"):
                relative = relative.split("/", 2)[2]
            if project and file.path.startswith(project.root.dirname + "/"):
                relative = file.path[len(project.root.dirname) + 1:]
            elif file.owner.workspace_name == label.workspace_name and label.package and relative.startswith(label.package + "/"):
                relative = relative[len(label.package) + 1:]
            if not relative or relative.startswith("/") or "\\" in relative or ":" in relative or any([part in ["", ".", ".."] for part in relative.split("/")]):
                fail("Invalid logical CMake resource path: " + relative)
            if relative in destinations and destinations[relative] != file:
                previous = result[destinations[relative]]
                fail("Conflicting CMake resource path " + relative + ": " + previous.label + " and " + str(file.owner))
            destinations[relative] = file
            result[file] = struct(path = relative, label = str(file.owner))
    return result

def esp_idf_is_translation_unit(file):
    """Whether a declared File is a supported independent translation unit."""
    return file.extension in _ESP_IDF_TRANSLATION_EXTENSIONS

def esp_idf_component_includes(label, files, includes, attribute):
    """Resolve ordered logical directories using only the owner's declared Files.

    Source/generated projections of one repository-relative directory share a
    logical identity. Independent matching directories are ambiguous. Dot/parent
    paths, and entries without a declared match, retain package-relative meaning.

    Args:
        label: Declaring component label.
        files: Own srcs and hdrs Files, never dependency inventories.
        includes: Ordered directory strings.
        attribute: Attribute name for diagnostics.

    Returns:
        Stably deduplicated execroot-relative compiler search directories.
    """
    package = "/".join([part for part in [label.workspace_root, label.package] if part])
    result = {}
    for value in includes:
        if value.startswith("/") or any([part in value for part in ["\\", ":", "$", "\000"]]):
            fail(str(label) + ": " + attribute + " requires relative directory paths: " + value)
        include = paths.normalize(value)
        candidates = {}
        if include != "." and ".." not in value.split("/"):
            for file in files:
                if file.is_directory:
                    continue
                logical = file.short_path
                if logical.startswith("../"):
                    logical = logical.split("/", 2)[2]
                parts = logical.split("/")[:-1]
                for size in range(1, len(parts) + 1):
                    directory = "/".join(parts[:size])
                    if directory != include and not directory.endswith("/" + include):
                        continue
                    identity = file.owner.workspace_name + "//" + directory
                    physical = file.path[:-len(logical)] + directory
                    candidates.setdefault(identity, {})[physical] = 0 if file.is_source else 1
        if len(candidates) > 1:
            fail(str(label) + ": ambiguous " + attribute + " entry " + repr(value) + "; matches " + ", ".join(sorted(candidates)) + ". Use a longer relative directory path or split the component declaration.")
        if candidates:
            projections = list(candidates.values())[0]
            for _, path in sorted([(kind, path) for path, kind in projections.items()]):
                result[path] = True
        else:
            path = paths.normalize(paths.join(package, include))
            if path == ".." or path.startswith("../"):
                fail(str(label) + ": " + attribute + " escapes the execution root: " + value)
            result[path] = True
    return list(result.keys())
