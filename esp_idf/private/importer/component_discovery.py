"""Repository-only raw candidate discovery; never chooses a chip or Kconfig."""

import hashlib
import json
from pathlib import Path

if __package__:
    from .component_manifest import (
        esp_idf_canonical_name,
        esp_idf_builtin_name,
        esp_idf_manager_capabilities,
        esp_idf_source_key,
    )
else:  # Direct hermetic repository invocation.
    from component_manifest import (
        esp_idf_canonical_name,
        esp_idf_builtin_name,
        esp_idf_manager_capabilities,
        esp_idf_source_key,
    )


def esp_idf_dependency_specs(dependency):
    """A conservative union, without evaluating an optional expression."""
    alternatives = [
        rule.version
        for rule in (dependency.matches or []) + (dependency.rules or [])
        if rule.version
    ]
    clauses = (dependency.matches or []) + (dependency.rules or [])
    if dependency.version or not clauses or any(not rule.version for rule in clauses):
        alternatives.append(dependency.version or "*")
    return sorted(set(alternatives))


def esp_idf_catalog_scan(request):
    """Inspect supplied manifests and return immutable candidates to materialize.

    Called iteratively by the extension as new candidate manifests become
    available. Local and overlay paths are only read after their owning declared
    repository boundary has been checked by Starlark.
    """
    esp_idf_manager_capabilities()
    from idf_component_tools.manager import ManifestManager

    manifests = [
        ManifestManager(item["path"], item["name"]).load()
        for item in request["manifests"]
    ]
    roots = [
        manifest
        for item, manifest in zip(request["manifests"], manifests)
        if item.get("root")
    ]
    manifest_keys = {
        str(Path(manifest.path).absolute()): item.get("key", item.get("label"))
        for item, manifest in zip(request["manifests"], manifests)
    }
    overrides = {}
    for manifest in roots:
        # ProjectRequirements.override_rules evaluates rules/matches. Acquisition
        # must retain every replacement before Kconfig or chip selection exists.
        for requirement in manifest.raw_requirements:
            if requirement.override_path:
                overrides.setdefault(
                    esp_idf_canonical_name(requirement.name, requirement.source), []
                ).append(requirement)
        for override in manifest.overrides:
            overrides.setdefault(override.target, []).append(
                override.to_requirement(manifest.manifest_manager)
            )
    candidates, needed, identities = {}, {}, set()
    seen = {tuple(query) for query in request.get("queries", [])}
    provided = request.get("provided", {})
    builtins = set(request.get("builtins", []))
    for item, manifest in zip(request["manifests"], manifests):
        from idf_component_tools.manifest import ComponentRequirement

        requirements = (
            [
                ComponentRequirement.fromdict(dependency)
                for dependency in item["dependencies"]
            ]
            if "dependencies" in item
            else manifest.raw_requirements
        )
        for original in requirements:
            # Include both the original and possible root overrides in a catalog
            # shared by independently activated BUILD manifest roots.
            dependencies = [original]
            identity = esp_idf_canonical_name(original.name, original.source)
            for target, replacements in overrides.items():
                if target == identity or esp_idf_canonical_name(target, original.source) == identity:
                    dependencies.extend(replacements)
            # The offline solver decides which root overrides are active.
            for dependency in dependencies:
                source = dependency.source
                identity = esp_idf_canonical_name(dependency.name, source)
                if source.meta:
                    continue
                identities.add(identity)
                if identity in provided:
                    needed[identity] = dict(
                        kind="provided", identity=identity, label=provided[identity]
                    )
                    continue
                if esp_idf_builtin_name(identity, source, builtins) is not None:
                    continue
                if source.type == "local":
                    parent = manifest_keys.get(
                        str(Path(source._manifest_manager.path).absolute()),
                        item.get("key", item.get("label")),
                    )
                    locator = (
                        identity + "|" + (dependency.override_path or dependency.path)
                    )
                    needed[parent + "|" + locator] = dict(
                        kind="local",
                        identity=identity,
                        parent=parent,
                        locator=locator,
                        path=str(source.resolved_path / "idf_component.yml"),
                    )
                    continue
                if not request.get("download", True):
                    continue
                for spec in esp_idf_dependency_specs(dependency):
                    source_key = esp_idf_source_key(source)
                    query = (
                        identity,
                        source_key,
                        spec,
                        bool(getattr(source, "pre_release", False)),
                    )
                    if query in seen:
                        continue
                    seen.add(query)
                    versions = source.versions(dependency.name, spec=spec, target=None)
                    for version in versions.versions:
                        record = dict(
                            identity=identity,
                            source=source_key,
                            version=str(version),
                            component_hash=version.component_hash,
                            targets=version.targets,
                            dependencies=[
                                item.model_dump(exclude_none=True)
                                for item in version.dependencies
                            ],
                        )
                        if source.type == "service":
                            from idf_component_tools.registry.service_details import (
                                get_storage_client,
                            )

                            details = get_storage_client(source.registry_url).component(
                                dependency.name, str(version)
                            )
                            record.update(kind="archive", url=details["download_url"])
                        elif source.type == "git":
                            record.update(
                                kind="git",
                                remote=source.repo,
                                commit=str(version),
                                subdir=source.repo_path,
                                refs=[spec],
                            )
                        else:
                            raise ValueError(
                                "Unsupported component source: " + source.type
                            )
                        key = hashlib.sha256(
                            json.dumps(
                                {
                                    field: value
                                    for field, value in record.items()
                                    if field != "refs"
                                },
                                sort_keys=True,
                            ).encode()
                        ).hexdigest()
                        if key in candidates and "refs" in record:
                            record["refs"] = sorted(
                                set(record["refs"] + candidates[key]["refs"])
                            )
                        candidates[key] = record
    return dict(candidates=candidates, needed=needed, queries=sorted(seen), identities=sorted(identities))
