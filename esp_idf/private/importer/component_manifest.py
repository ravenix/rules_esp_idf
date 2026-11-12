"""Shared manifest semantics and identities; no acquisition or process execution."""


def esp_idf_canonical_name(name, source=None):
    """Use the source's upstream semantics; never invent a registry for Git/local."""
    return source.normalized_name(name) if source is not None else name


def esp_idf_component_name(identity):
    """Native managed-component spelling, distinct from its full identity."""
    from idf_component_tools.build_system_tools import build_name

    return build_name(identity)


def esp_idf_builtin_name(identity, source, builtins):
    """Only the source's default registry identity can bind an SDK builtin."""
    if source.type != "service":
        return None
    name = identity.rsplit("/", 1)[-1]
    return name if name in builtins and source.normalized_name(name) == identity else None


def esp_idf_manifest_conditions(manifest, values):
    """Capture active constraints as well as public/private compile requirements."""
    from idf_component_tools.debugger import KCONFIG_CONTEXT

    context = KCONFIG_CONTEXT.get()
    context.sdkconfig.clear()
    context.sdkconfig.update(values)
    result = {"public": [], "private": [], "available": [], "versions": {}}
    for dependency in manifest.requirements:
        if dependency.meta or not dependency.meet_optional_dependencies:
            continue
        identity = esp_idf_canonical_name(dependency.name)
        result["available"].append(identity)
        result["versions"][identity] = dependency.version_spec
        if dependency.is_required:
            result["public" if dependency.is_public else "private"].append(identity)
    return result


def esp_idf_manager_capabilities():
    """Require the upstream interfaces used for raw discovery and offline solving."""
    from idf_component_manager.version_solver.version_solver import VersionSolver
    from idf_component_tools.manifest import Manifest
    from idf_component_tools.utils import ProjectRequirements

    if (
        not hasattr(VersionSolver, "_dependencies_with_local_precedence")
        or not hasattr(Manifest, "raw_requirements")
        or not hasattr(ProjectRequirements, "override_rules")
    ):
        raise ValueError(
            "This SDK Component Manager lacks the required raw-manifest/offline-solver interfaces"
        )


def esp_idf_catalog_environment(catalogs):
    """Bind the same explicit manifest parameters in acquisition and BUILD."""
    environment = {}
    for catalog in catalogs:
        for key, value in catalog.get("environment", {}).items():
            if key.upper() in (
                "IDF_COMPONENT_MANAGER",
                "IDF_COMPONENT_CHECK_NEW_VERSION",
                "IDF_SKIP_CHECK_SUBMODULES",
            ):
                raise ValueError("Reserved component environment variable: " + key)
            if key in environment and environment[key] != value:
                raise ValueError("Conflicting component catalog environment: " + key)
            environment[key] = value
    return environment


def esp_idf_source_key(source):
    """Portable source identity; local paths are bound separately to Files."""
    if source.type == "service":
        return "registry:" + source.registry_url.rstrip("/")
    if source.type == "git":
        return "git:" + source.repo + ":" + source.repo_path
    if source.type == "local":
        return "local:" + str(source.resolved_path)
    return source.type
