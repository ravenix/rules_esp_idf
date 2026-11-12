"""BUILD-only upstream solving against a closed catalog; no acquisition fallback."""

import os
from pathlib import Path

from esp_idf.private.common.serialization import esp_idf_file_digest

from .component_manifest import (
    esp_idf_canonical_name,
    esp_idf_builtin_name,
    esp_idf_component_name,
    esp_idf_catalog_environment,
    esp_idf_manager_capabilities,
    esp_idf_manifest_conditions,
    esp_idf_source_key,
)


class EspIdfComponentCatalog:
    """Own candidates, bindings, provenance and action-local manifest lookups."""

    def __init__(self, sdk, catalogs, imports):
        self.register(catalogs)
        self.register_provided(imports)
        self.builtin = {
            p.name
            for p in (sdk / "components").iterdir()
            if (p / "CMakeLists.txt").is_file()
        }
        self.loaded, self.owners = {}, {}
        self.by_identity = {}
        for key, entry in self.entries.items():
            self.by_identity.setdefault(entry["identity"], []).append((key, entry))

    def register(self, catalogs):
        self.entries, self.provided, self.bindings = {}, {}, {}
        for catalog in catalogs:
            for key, item in catalog["candidates"].items():
                if key in self.entries and self.entries[key] != item:
                    raise ValueError("Conflicting component candidate: " + key)
                self.entries[key] = item
            for parent, edges in catalog.get("bindings", {}).items():
                for locator, key in edges.items():
                    previous = self.bindings.setdefault(parent, {}).get(locator)
                    if previous is not None and previous != key:
                        raise ValueError(
                            "Conflicting local dependency binding: " + locator
                        )
                    self.bindings[parent][locator] = key
            for identity, key in catalog.get("provided", {}).items():
                if identity in self.provided and self.provided[identity] != key:
                    raise ValueError("Conflicting provided dependency: " + identity)
                self.provided[identity] = key

    def register_provided(self, imports):
        from idf_component_tools.manager import ManifestManager

        for key, item in imports.items():
            identity = item["identity"]
            path = Path(item["root"]) / "idf_component.yml"
            if not path.is_file():
                continue
            entry = dict(
                identity=identity,
                source="provided",
                version=str(
                    ManifestManager(path.parent, item["name"]).load().version or "*"
                ),
                path=str(path),
                kind="provided",
                name=item["name"],
            )
            if identity in self.provided:
                other = self.entries[self.provided[identity]]
                if Path(other["path"]).resolve() != path.resolve():
                    raise ValueError(
                        "Conflicting manual/managed component: " + identity
                    )
            self.entries[key] = entry
            self.provided[identity] = key

    def manifest(self, key):
        entry = self.entries[key]
        from idf_component_tools.manager import ManifestManager

        path = Path(entry["path"])
        if str(path) not in self.loaded:
            self.loaded[str(path)] = ManifestManager(
                path.parent, entry.get("name") or entry["identity"].replace("/", "__")
            ).load()
            self.owners[str(Path(self.loaded[str(path)].path).absolute())] = key
        return self.loaded[str(path)]

    def normalize_spec(self, source, spec):
        if source.original_type != "git" or source.catalog_key.startswith("provided:"):
            return spec or "*"
        commits = {
            entry["commit"]
            for entry in self.entries.values()
            if entry["identity"] == source.identity
            and entry["source"] == source.catalog_key
            and (
                (spec or "*") in entry.get("refs", [entry.get("ref")])
                or entry.get("commit") == spec
            )
        }
        if len(commits) != 1:
            raise ValueError(
                "Missing or ambiguous catalog Git ref: "
                + source.identity
                + "@"
                + str(spec)
            )
        return next(iter(commits))

    def versions(self, source, name, spec="*", target=None):
        from idf_component_tools.semver import match
        from idf_component_tools.utils import (
            ComponentWithVersions,
            HashedComponentVersion,
        )

        result = []
        for key, entry in self.by_identity.get(esp_idf_canonical_name(name, source), []):
            if source.catalog_key.startswith("provided:"):
                if self.provided.get(entry["identity"]) != key:
                    continue
            elif entry["source"] != source.catalog_key:
                continue
            version = entry["version"]
            if source.original_type == "git" and not source.catalog_key.startswith(
                "provided:"
            ):
                if (
                    spec not in entry.get("refs", [entry.get("ref")])
                    and entry.get("commit") != spec
                ):
                    continue
            elif spec != "*" and (version == "*" or not match(spec, version)):
                continue
            manifest = self.manifest(key)
            targets = entry.get("targets", manifest.targets)
            if target and targets and target not in targets:
                continue
            from idf_component_tools.semver import SimpleSpec
            from idf_component_tools.utils import ComponentVersion

            parsed = ComponentVersion(version)
            if (
                source.original_type == "service"
                and parsed.is_semver
                and parsed.semver.prerelease
                and not source.allow_prerelease
                and not SimpleSpec(spec).contains_prerelease
            ):
                continue
            from idf_component_tools.manifest import ComponentRequirement

            dependencies = (
                [ComponentRequirement.fromdict(item) for item in entry["dependencies"]]
                if entry.get("kind") == "git"
                else manifest.raw_requirements
            )
            result.append(
                HashedComponentVersion(
                    version,
                    component_hash=key,
                    dependencies=dependencies,
                    targets=targets,
                )
            )
        return ComponentWithVersions(name=name, versions=result)

    def solver(self, roots):
        from idf_component_manager.version_solver.version_solver import VersionSolver
        from idf_component_tools.manifest import Manifest
        from idf_component_tools.sources.base import BaseSource
        from idf_component_tools.utils import ProjectRequirements

        catalog = self

        class EspIdfCatalogSource(BaseSource):
            catalog_key: str
            original_type: str
            original_spec: str = "*"
            allow_prerelease: bool = False
            identity: str

            @property
            def hash_key(self):
                return self.catalog_key

            def normalize_spec(self, spec):
                return catalog.normalize_spec(self, spec)

            def versions(self, name, spec="*", target=None):
                return catalog.versions(self, name, spec, target)

            def download(self, component, download_path):
                raise ValueError("Downloads are forbidden during BUILD configuration")

            def version_checksums(self, component):
                return None

        class EspIdfOfflineSolver(VersionSolver):
            def _dependencies_with_local_precedence(
                self, dependencies, *args, **kwargs
            ):
                result = []
                for dependency in super()._dependencies_with_local_precedence(
                    dependencies, *args, **kwargs
                ):
                    identity = esp_idf_canonical_name(dependency.name, dependency.source)
                    if not dependency.meet_optional_dependencies:
                        continue
                    source = dependency.source
                    builtin = esp_idf_builtin_name(identity, source, catalog.builtin)
                    if source.meta:
                        result.append(dependency)
                        continue
                    if identity in catalog.provided:
                        key = "provided:" + identity
                    elif builtin is not None:
                        catalog.active_builtins[identity] = builtin
                        if getattr(self, "_esp_idf_edges", False):
                            result.append(dependency)
                        continue
                    elif source.type == "local":
                        parent = catalog.owners.get(
                            str(Path(source._manifest_manager.path).absolute())
                        )
                        locator = (
                            identity
                            + "|"
                            + (dependency.override_path or dependency.path)
                        )
                        binding = catalog.bindings.get(parent, {}).get(locator)
                        if binding is None or binding not in catalog.entries:
                            raise ValueError(
                                "Local dependency is not bound in the source catalog: "
                                + locator
                            )
                        key = catalog.entries[binding]["source"]
                    else:
                        key = esp_idf_source_key(source)
                    dependency = dependency.model_copy(deep=True)
                    dependency._source = EspIdfCatalogSource(
                        catalog_key=key,
                        identity=identity,
                        original_type=source.type,
                        original_spec=dependency.version_spec,
                        allow_prerelease=bool(getattr(source, "pre_release", False)),
                    )
                    result.append(dependency)
                return result

        return EspIdfOfflineSolver(
            ProjectRequirements([Manifest.fromdict({"dependencies": {}}), *roots])
        )

    def edges(self, solver, requirements):
        public, private = [], []
        solver._esp_idf_edges = True
        try:
            for dependency in solver._dependencies_with_local_precedence(requirements):
                if not dependency.meta and dependency.is_required:
                    identity = esp_idf_canonical_name(dependency.name)
                    (public if dependency.is_public else private).append(identity)
        finally:
            solver._esp_idf_edges = False
        return dict(public=public, private=private)

    def solve(self, manifests, values):
        from idf_component_tools.debugger import KCONFIG_CONTEXT
        from idf_component_tools.manager import ManifestManager
        from idf_component_tools.manifest import ComponentRequirement

        context = KCONFIG_CONTEXT.get()
        context.sdkconfig.clear()
        context.sdkconfig.update(values)
        context.missed_keys.clear()
        root_manifests = [
            ManifestManager(Path(item["path"]).parent, item["name"]).load()
            for item in manifests
        ]
        for item, manifest in zip(manifests, root_manifests):
            self.owners[str(Path(manifest.path).absolute())] = item["label"]
        self.active_builtins = {}
        solver = self.solver(root_manifests)
        selected, roots, source_conditions, source_requirements = {}, {}, {}, {}
        selected_keys = {}
        for component in solver.solve().dependencies:
            if component.source.meta:
                continue
            choices = component.source.versions(
                component.name, str(component.version), os.environ.get("IDF_TARGET")
            ).versions
            keys = [
                version.component_hash
                for version in choices
                if str(version) == str(component.version)
            ]
            if len(set(keys)) != 1:
                raise ValueError(
                    "Ambiguous/missing catalog provenance: " + component.name
                )
            key = keys[0]
            entry = self.entries[key]
            selected[entry["identity"]] = entry
            selected_keys[entry["identity"]] = key
            name = entry.get("name") or esp_idf_component_name(entry["identity"])
            source_conditions[name] = esp_idf_manifest_conditions(
                self.manifest(key), values
            )
        resolved = {
            **self.active_builtins,
            **{identity: entry.get("name") or esp_idf_component_name(identity) for identity, entry in selected.items()},
        }
        owners = {}
        for identity, name in sorted(resolved.items()):
            if name in owners and owners[name] != identity:
                first = owners[name]
                raise ValueError("Conflicting native component name " + name + ": "
                    + first + " (" + selected.get(first, {}).get("source", "SDK") + ") and "
                    + identity + " (" + selected.get(identity, {}).get("source", "SDK") + ")")
            owners[name] = identity
        for identity, entry in selected.items():
            name = entry.get("name") or esp_idf_component_name(identity)
            requirements = (
                [ComponentRequirement.fromdict(item) for item in entry["dependencies"]]
                if entry.get("kind") == "git"
                else self.manifest(selected_keys[identity]).requirements
            )
            source_requirements[name] = {
                scope: [resolved[identity] for identity in identities]
                for scope, identities in self.edges(solver, requirements).items()
            }
        for item, manifest in zip(manifests, root_manifests):
            edges = self.edges(solver, manifest.requirements)
            roots[item["label"]] = dict(
                name=item["name"],
                path=item["path"],
                conditions=esp_idf_manifest_conditions(manifest, values),
                **edges,
                digest=esp_idf_file_digest(item["path"]),
            )
        return dict(
            manifests=roots,
            selected=sorted(selected),
            source_conditions=source_conditions,
            missing=sorted(context.missed_keys),
            source_requirements=source_requirements,
            resolved_components=resolved,
            resolved_sources={
                identity: dict(
                    version=entry["version"],
                    source=entry["source"],
                    component_hash=entry.get("component_hash"),
                )
                for identity, entry in selected.items()
            },
            source_roots={
                entry.get("name")
                or esp_idf_component_name(identity): dict(
                    path=str(Path(entry["path"]).parent.absolute()),
                    token="$COMPONENT_"
                    + (
                        entry.get("name")
                        or esp_idf_component_name(identity)
                    ),
                )
                for identity, entry in selected.items()
            },
        )


def esp_idf_catalog_solve(sdk, manifests, imports, catalogs, values, sdk_version):
    """Solve only active roots with upstream semantics and closed File inputs."""
    os.environ.update(esp_idf_catalog_environment(catalogs))
    esp_idf_manager_capabilities()
    return EspIdfComponentCatalog(sdk, catalogs, imports).solve(manifests, values)
