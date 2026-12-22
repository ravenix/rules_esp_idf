"""Central SDK-extension materialization for automatic and explicit requests."""

load("//esp_idf/private/repositories:compatibility_repositories.bzl", "esp_idf_compiler_family_repository", "esp_idf_platform_repository", "esp_idf_toolset_binding")
load("//esp_idf/private/repositories:compiler_compatibility.bzl", "esp_idf_compiler_family")
load("//esp_idf/private/repositories:compiler_payload.bzl", "esp_idf_compiler_payload_repository")
load("//esp_idf/private/repositories:tool_repositories.bzl", "esp_idf_chip_repository", "esp_idf_distribution_repository")

def _esp_idf_declare(registry, name, rule, **attrs):
    if name in registry:
        previous = registry[name]
        if rule == esp_idf_compiler_family_repository and previous.rule == rule:
            payloads = sorted(depset(previous.attrs["payloads"] + attrs["payloads"]).to_list())
            attrs = dict(attrs, payloads = payloads)
            previous = struct(rule = rule, attrs = dict(previous.attrs, payloads = payloads))
        if rule == esp_idf_distribution_repository and previous.rule == rule:
            old = json.decode(previous.attrs["tool"])
            new = json.decode(attrs["tool"])
            urls = sorted(depset(old["url"] + new["url"]).to_list())
            old["url"], new["url"] = urls, urls
            if old != new:
                fail("Shared distribution identity collision: " + name)
            attrs = dict(attrs, tool = json.encode(new))
            previous = struct(rule = rule, attrs = dict(previous.attrs, tool = json.encode(old)))
        if previous.rule != rule or previous.attrs != attrs:
            fail("Shared tool identity collision: " + name)
    registry[name] = struct(rule = rule, attrs = attrs)

def esp_idf_declare_shared(registry):
    """Declare shared.

    Args:
        registry: Shared repository declarations keyed by complete materialization identity.
    """
    for name in sorted(registry):
        entry = registry[name]
        entry.rule(name = name, **entry.attrs)

# Bazel callback signatures retain parameters even when no inputs are needed.
# buildifier: disable=unused-variable
def esp_idf_bind_toolset(ctx, name, request, compatible, registry):
    """Bind a selected SDK tool request to shared physical distributions.

    Args:
        ctx: Bazel rule, repository or module-extension context.
        name: Name of the target declared in the current package.
        request: Validated toolset request including reviewed archive provenance.
        compatible: Additional consumer compatibility constraints.
        registry: Shared repository declarations keyed by complete materialization identity.
    """
    repositories = {}
    compiler = request["compiler"]
    for key, tool in request["tools"].items():
        # Full archive hash and extraction layout, independent of SDK instance.
        repository = "esp_dist_" + request["host"] + "_" + key + "_" + str(tool["strip_container_dirs"]) + "_" + tool["sha256"]

        # export_paths/export_vars belong to the binding, not extraction.
        formats = [suffix for suffix in [".tar.gz", ".tar.xz", ".tar.bz2", ".tar.zst", ".zip", ".tgz", ".tar"] if tool["archive"].endswith(suffix)]
        if not formats:
            fail("Unsupported tool archive name: " + tool["archive"])

        # Twelve hex digits shorten the display/version name only. The complete
        # SHA-256 remains both the acquisition check and repository cache identity.
        material = dict(name = tool["name"], version = tool["sha256"][:12], archive = "archive" + formats[0], url = [tool["url"]], sha256 = tool["sha256"], strip_container_dirs = tool["strip_container_dirs"])
        _esp_idf_declare(registry, repository, esp_idf_distribution_repository, tool = json.encode(material), compiler = key == compiler, host = request["host"])
        repositories[key] = repository
    chip = "esp_chip_" + request["chip"]
    _esp_idf_declare(registry, chip, esp_idf_chip_repository)
    compiler_repo = repositories[compiler]
    payload_repo = compiler_repo + "_payload"
    _esp_idf_declare(registry, payload_repo, esp_idf_compiler_payload_repository, metadata = "@" + compiler_repo + "//:distribution.json")
    triple = request["triple"]
    compiler_prefix = "@" + compiler_repo + "//:"
    chip_constraint = "@" + chip + "//:chip"
    family = None
    family_spec = esp_idf_compiler_family(request)
    if family_spec:
        family = "esp_compiler_" + str(hash(json.encode(family_spec))).replace("-", "n")
        _esp_idf_declare(registry, family, esp_idf_compiler_family_repository, spec = json.encode(family_spec), payloads = ["@" + payload_repo + "//:payload.json"])
        compiler_constraint = None
    else:
        # Complete external descriptors/old fixture requests retain their binding.
        compiler_constraint = compiler_prefix + "compiler_" + triple
    constraints = [str(Label("@platforms//cpu:" + request["cpu"])), str(Label("@platforms//os:none")), chip_constraint]
    if compiler_constraint:
        constraints.append(compiler_constraint)
    constraints += sorted(depset([str(label) for label in compatible]).to_list())

    # This hash only shortens compatibility label names. _esp_idf_declare checks the
    # entire specification; artifact identity uses the full archive SHA above.
    platform = "esp_target_" + (family if family_spec else compiler_repo) + "_" + triple + "_" + request["chip"] + "_" + str(hash(json.encode(constraints))).replace("-", "n")
    platform_attrs = dict(constraints = constraints)
    if family_spec:
        platform_attrs["family"] = "@" + family + "//:contracts.json"
    _esp_idf_declare(registry, platform, esp_idf_platform_repository, **platform_attrs)
    binding_attrs = dict(platforms = "@" + platform + "//:platforms.json") if family_spec else dict(platform = "@" + platform + "//:platform")
    esp_idf_toolset_binding(name = name, request = json.encode(request), compiler_metadata = "@" + payload_repo + "//:payload.json", roots = {"@" + repository + "//:distribution.json": key for key, repository in repositories.items()}, chip_constraint = chip_constraint, constraints = constraints, cc_toolchain = compiler_prefix + "cc_" + triple, **binding_attrs)
