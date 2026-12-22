"""Pure ESP-IDF tools.json selection; no processes, downloads or host probing."""

load("//esp_idf/private/repositories:host_platforms.bzl", "esp_idf_host_names")

# Compiler roles are selected from SDK metadata, never from a chip whitelist.
def esp_idf_compiler_for_target(manifest, chip, triple = None):
    """Find the SDK compiler distribution for a target and optional GCC prefix.

    Args:
        manifest: Manifest used by this declaration.
        chip: Chip used by this declaration.
        triple: Triple used by this declaration.

    Returns:
        The selected value or declared provider contract.
    """
    candidates = []
    seen = {}
    for tool in manifest.get("tools", []):
        name = tool.get("name", "")
        if name in seen:
            return struct(error = "Duplicate tool: " + name, name = None)
        seen[name] = True
        if not name.endswith("-elf") or chip not in tool.get("supported_targets", []):
            continue
        if triple and name != triple and not (triple.startswith("xtensa-") and name == "xtensa-esp-elf"):
            continue
        candidates.append(name)
    if len(candidates) != 1:
        return struct(error = "Expected one SDK compiler backend for chip " + chip + "; candidates: " + str(candidates), name = None)
    return struct(error = None, name = candidates[0])

# Origin: SDK tools/tools_schema.json tool options and platform_overrides.
# Rationale: Supported parser vocabulary; fail on unknown semantics rather than silently ignore them.
_ESP_IDF_OPTION_FIELDS = ["install", "export_paths", "export_vars", "version_cmd", "version_regex", "version_regex_replace"]

# Origin: SDK tools/tools_schema.json tool records.
# Rationale: Closed supported schema fields plus overridable options; SDK supplies all values.
_ESP_IDF_TOOL_FIELDS = ["name", "description", "info_url", "license", "versions", "supported_targets", "strip_container_dirs", "platform_overrides", "is_executable", "tool_info_file"] + _ESP_IDF_OPTION_FIELDS

def _esp_idf_error(message):
    return struct(error = message, tools = {})

def _esp_idf_relative(path):
    return type(path) == "string" and not path.startswith("/") and "\\" not in path and ":" not in path and all([part not in [".", ".."] for part in path.split("/")])

def esp_idf_resolve_tools(manifest, chip, host = None, versions = {}, compiler = None, compiler_only = False):
    """Return normalized tool records or an error, without side effects.

    Args:
        manifest: Manifest used by this declaration.
        chip: Chip used by this declaration.
        host: Host used by this declaration.
        versions: Versions used by this declaration.
        compiler: Selected GCC executable artifact.
        compiler_only: Compiler only used by this declaration.

    Returns:
        The selected value or declared provider contract.
    """
    if type(manifest) != "dict" or type(manifest.get("version")) != "int" or manifest["version"] not in [1, 2, 3]:
        return _esp_idf_error("Supported ESP-IDF tools.json format versions are 1, 2 and 3")
    if host not in esp_idf_host_names():
        return _esp_idf_error("Unknown ESP-IDF tool host: " + str(host) + "; expected one of " + str(esp_idf_host_names()))
    if type(manifest.get("tools")) != "list":
        return _esp_idf_error("tools.json must contain a tools array")
    if any([type(tool) != "dict" or type(tool.get("name")) != "string" for tool in manifest["tools"]]):
        return _esp_idf_error("Every tool must have a name")
    if not compiler:
        resolved = esp_idf_compiler_for_target(manifest, chip)
        if resolved.error:
            return _esp_idf_error(resolved.error)
        compiler = resolved.name
    selected = [compiler] if compiler_only else [compiler, "cmake", "ninja"]
    if type(versions) != "dict" or any([key not in selected or type(value) != "string" or not value for key, value in versions.items()]):
        return _esp_idf_error("Version overrides must name a selected tool and an exact version")
    if type(manifest.get("tools")) != "list":
        return _esp_idf_error("tools.json must contain a tools array")
    indexed = {}
    for tool in manifest["tools"]:
        if type(tool) != "dict" or type(tool.get("name")) != "string":
            return _esp_idf_error("Every tool must have a name")
        if tool["name"] in indexed:
            return _esp_idf_error("Duplicate tool: " + tool["name"])
        indexed[tool["name"]] = tool
    result = {}
    for name in selected:
        if name not in indexed:
            return _esp_idf_error("SDK does not provide required tool: " + name)
        tool = dict(indexed[name])
        if any([key not in _ESP_IDF_TOOL_FIELDS for key in tool]):
            return _esp_idf_error("Unknown metadata field on selected tool: " + name)
        overrides = tool.get("platform_overrides", [])
        if type(overrides) != "list":
            return _esp_idf_error("Invalid platform_overrides: " + name)
        for override in overrides:
            if type(override) != "dict" or type(override.get("platforms")) != "list" or any([key not in _ESP_IDF_OPTION_FIELDS + ["platforms"] for key in override]):
                return _esp_idf_error("Invalid platform override: " + name)
            if host in override["platforms"]:
                for key, value in override.items():
                    if key != "platforms":
                        tool[key] = value
        targets = tool.get("supported_targets")
        if type(targets) != "list" or (chip not in targets and "all" not in targets):
            return _esp_idf_error("Tool " + name + " does not support chip " + chip)
        if tool.get("install") not in ["always", "on_request"]:
            return _esp_idf_error("Selected tool is not installable: " + name)
        if tool.get("is_executable", True) != True or tool.get("tool_info_file"):
            return _esp_idf_error("Unsupported executable metadata for tool: " + name)
        strip = tool.get("strip_container_dirs", 0)

        # Module extraction guard: at most 16 nested archive containers; reject
        # pathological metadata rather than doing unbounded extraction work.
        if type(strip) != "int" or strip < 0 or strip > 16:
            return _esp_idf_error("Invalid strip_container_dirs: " + name)
        paths = tool.get("export_paths")
        if type(paths) != "list" or not paths:
            return _esp_idf_error("Missing export_paths: " + name)
        exports = []
        for parts in paths:
            if type(parts) != "list" or any([not _esp_idf_relative(part) or "/" in part for part in parts]):
                return _esp_idf_error("Invalid export path: " + name)
            exports.append("/".join([part for part in parts if part]))
        variables = tool.get("export_vars", {})
        if type(variables) != "dict" or any([type(key) != "string" or type(value) != "string" or "${" in value.replace("${TOOL_PATH}", "") for key, value in variables.items()]):
            return _esp_idf_error("Unsupported export_vars: " + name)
        candidates = []
        seen = {}
        if type(tool.get("versions")) != "list":
            return _esp_idf_error("Missing tool versions: " + name)
        for version in tool["versions"]:
            if type(version) != "dict" or type(version.get("name")) != "string" or version.get("status") not in ["recommended", "supported", "deprecated"]:
                return _esp_idf_error("Invalid version record: " + name)
            if version["name"] in seen:
                return _esp_idf_error("Duplicate version: " + name + "@" + version["name"])
            seen[version["name"]] = True

            # ESP-IDF explicitly permits Windows x64 tools on Windows ARM64.
            # Preserve that upstream fallback before architecture-neutral data.
            download_host = host if host in version else "win64" if host == "win-arm64" and "win64" in version else "any"
            download = version.get(download_host)
            wanted = version["name"] == versions[name] if name in versions else version["status"] == "recommended"
            if wanted and download != None:
                candidates.append((version, download, download_host))
        if len(candidates) != 1:
            return _esp_idf_error("Expected one downloadable " + (versions[name] if name in versions else "recommended version") + " for " + name + " on " + host)
        version, download, download_host = candidates[0]
        if type(download) != "dict" or any([key not in ["url", "sha256", "size", "rename_dist"] for key in download]):
            return _esp_idf_error("Invalid download record: " + name)
        digest = download.get("sha256", "")

        # SHA-256 wire encoding is 256 bits / 4 bits per hex digit = 64 digits.
        if type(digest) != "string" or len(digest) != 64 or any([char not in "0123456789abcdefABCDEF" for char in digest.elems()]):
            return _esp_idf_error("Missing or invalid SHA-256: " + name)
        url = download.get("url")
        if type(url) != "string" or not url.startswith("https://") or type(download.get("size")) != "int" or download["size"] <= 0:
            return _esp_idf_error("Missing HTTPS URL or archive size: " + name)
        archive = download.get("rename_dist") or url.rsplit("/", 1)[-1]
        if not _esp_idf_relative(archive) or "/" in archive or not any([archive.endswith(suffix) for suffix in [".tar.gz", ".tar.xz", ".tar.bz2", ".tgz", ".zip"]]):
            return _esp_idf_error("Unsupported archive name: " + name)
        result[name] = dict(download_host = download_host, name = name, version = version["name"], status = version["status"], overridden = name in versions, url = url, sha256 = digest.lower(), size = download["size"], archive = archive, strip_container_dirs = strip, export_paths = exports, export_vars = variables)
    return struct(error = None, tools = result)
