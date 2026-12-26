"""Production candidate enumeration and offline upstream-solver regressions."""

import os
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from esp_idf.private.importer.component_catalog import esp_idf_catalog_solve
from esp_idf.private.importer.component_discovery import esp_idf_catalog_scan
from esp_idf.private.importer.component_manifest import esp_idf_catalog_environment


class EspIdfComponentCatalogTest(unittest.TestCase):
    def test_catalog_parameters_are_shared_and_conflicts_fail(self):
        catalogs = [dict(environment={'COMPONENT_VERSION': '1.2.3'}), dict(environment={'REGISTRY': 'https://example.org'})]
        self.assertEqual(esp_idf_catalog_environment(catalogs), dict(COMPONENT_VERSION='1.2.3', REGISTRY='https://example.org'))
        catalogs.append(dict(environment={'COMPONENT_VERSION': '2.0.0'}))
        with self.assertRaisesRegex(ValueError, 'Conflicting component catalog environment: COMPONENT_VERSION'):
            esp_idf_catalog_environment(catalogs)

    def test_manifest_parameters_cannot_enable_sdk_acquisition(self):
        for key in ('IDF_COMPONENT_MANAGER', 'IDF_COMPONENT_CHECK_NEW_VERSION', 'IDF_SKIP_CHECK_SUBMODULES'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'Reserved component environment'):
                esp_idf_catalog_environment([dict(environment={key: '1'})])

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='esp-idf-catalog-test-')
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.sdk = self.root / 'sdk'
        for component in ['freertos', 'log']:
            path = self.sdk / 'components' / component
            path.mkdir(parents=True)
            (path / 'CMakeLists.txt').touch()
        self.environment = patch.dict(os.environ, IDF_TARGET='esp32c5', IDF_VERSION='6.1.0', IDF_PATH=str(self.sdk))
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.candidates = {}
        self.overlays = {}
        self.bindings = {}

    def manifest(self, name, content):
        path = self.root / name / 'idf_component.yml'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return dict(path=str(path), name=name.replace('/', '__'), label='@@//:' + name + '/idf_component.yml', root=True)

    def candidate(self, name, version, dependencies='', targets=None, source='registry:https://components.espressif.com'):
        manifest = self.manifest(name + '/' + version, 'version: ' + version + '\n' + dependencies)
        key = name + '@' + version
        self.candidates[key] = dict(identity=name, version=version, path=manifest['path'], source=source, targets=targets or [], kind='archive')
        return key

    def solve(self, roots, values=None, imports=None):
        catalog = dict(candidates=self.candidates, provided=self.overlays, bindings=self.bindings)
        with patch('idf_component_tools.sources.web_service.WebServiceSource.versions', side_effect=AssertionError('network')):
            return esp_idf_catalog_solve(self.sdk, roots, imports or {}, [catalog], values or {}, '6.1.0')

    def test_native_requirement_names_use_sdk_namespace_resolution_and_local_precedence(self):
        from esp_idf.private.importer.build_system import esp_idf_manifest_requirements

        build = self.root / "build"
        (build / "config").mkdir(parents=True)
        (build / "config/sdkconfig.json").write_text("{}")
        native = build / "native.json"
        native.write_text(json.dumps({"attestation": {"PRIV_REQUIRES": ["json_generator", "log"]}}))
        components = ["attestation", str(self.root / "attestation"),
                      "espressif__json_generator", str(self.root / "managed"), "log", str(self.sdk / "components/log")]
        output = build / "requirements.cmake"
        with patch("idf_component_tools.sources.web_service.WebServiceSource.versions", side_effect=AssertionError("network")):
            esp_idf_manifest_requirements(output, components, native=native)
            text = output.read_text()
            self.assertIn('"attestation" PRIV_REQUIRES ""', text)
            self.assertIn('"attestation" PRIV_REQUIRES "espressif__json_generator" APPEND', text)
            self.assertNotIn('PRIV_REQUIRES "json_generator" APPEND', text)
            # A concrete local component retains native SDK precedence.
            esp_idf_manifest_requirements(output, components + ["json_generator", str(self.root / "local")], native=native)
            self.assertIn('"attestation" PRIV_REQUIRES "json_generator" APPEND', output.read_text())

    def test_manual_import_identity_uses_its_declared_cmake_name(self):
        key = self.candidate('vendor/library', '1.0.0')
        root = self.manifest('app', 'dependencies:\n  vendor/library: "1.0.0"\n')
        manual = {'@@//:driver': dict(identity='vendor/library', name='driver', root=str(Path(self.candidates[key]['path']).parent))}
        result = self.solve([root], imports=manual)
        self.assertEqual(result['manifests'][root['label']]['private'], ['vendor/library'])
        self.assertIn('driver', result['source_roots'])
        self.assertIn('vendor/library', result['resolved_sources'])
        self.assertEqual(result['resolved_components']['vendor/library'], 'driver')

    def test_registry_namespaces_remain_distinct_and_shorthand_uses_upstream_default(self):
        for identity in ('espressif/library', 'vendor/library', 'another/library'):
            self.candidate(identity, '1.0.0')
        root = self.manifest('app', 'dependencies:\n  library: "1.0.0"\n  vendor/library: "1.0.0"\n  another/library: "1.0.0"\n')
        result = self.solve([root])
        self.assertEqual(result['resolved_components'], {
            identity: identity.replace('/', '__') for identity in
            ('espressif/library', 'vendor/library', 'another/library')})
        self.assertEqual(set(result['manifests'][root['label']]['private']), set(result['resolved_components']))

    def test_unqualified_git_identity_is_not_a_registry_identity(self):
        remote, commit = 'https://example.org/library.git', 'b' * 40
        key = self.candidate('library', '1.0.0', source='git:' + remote + ':.')
        self.candidates[key].update(kind='git', version=commit, commit=commit, refs=['main'], dependencies=[])
        root = self.manifest('app', 'dependencies:\n  library:\n    git: ' + remote + '\n    version: main\n')
        self.assertEqual(self.solve([root])['resolved_components'], {'library': 'library'})
        scanned = esp_idf_catalog_scan(dict(manifests=[root], download=False))
        self.assertEqual(scanned['identities'], ['library'])

    def test_another_namespace_cannot_resolve_to_an_sdk_builtin(self):
        self.candidate('vendor/freertos', '1.0.0')
        root = self.manifest('app', 'dependencies:\n  freertos: "*"\n  vendor/freertos: "1.0.0"\n')
        self.assertEqual(self.solve([root])['resolved_components'], {
            'espressif/freertos': 'freertos', 'vendor/freertos': 'vendor__freertos'})

    def test_short_override_is_discovered_under_the_registry_default(self):
        root = self.manifest('app', '''dependencies:
  library: "1.0.0"
overrides:
  - library:
      with:
        vendor/replacement:
          version: "2.0.0"
''')
        scanned = esp_idf_catalog_scan(dict(manifests=[root], provided={'vendor/replacement': '@overlay//:idf_component.yml'}, download=False))
        self.assertEqual(scanned['needed']['vendor/replacement']['kind'], 'provided')

    def test_unqualified_local_binding_survives_relocation(self):
        first = self.candidate('vendor/first', '1.0.0', 'dependencies:\n  local_component:\n    path: ../unavailable\n')
        second = self.candidate('local_component', '1.0.0', source='local:@@//:local/idf_component.yml')
        self.overlays['vendor/first'] = first
        self.bindings[first] = {'local_component|../unavailable': second}
        root = self.manifest('app', 'dependencies:\n  vendor/first: "1.0.0"\n')
        result = self.solve([root])
        self.assertEqual(result['resolved_components'], {'vendor/first': 'vendor__first', 'local_component': 'local_component'})
        self.assertEqual(result['source_requirements']['vendor__first']['private'], ['local_component'])

    def test_distinct_manual_identities_cannot_overwrite_one_native_name(self):
        imports = {}
        for identity in ('vendor/first', 'another/second'):
            key = self.candidate(identity, '1.0.0')
            imports[identity] = dict(identity=identity, name='same_native_name', root=str(Path(self.candidates[key]['path']).parent))
        root = self.manifest('app', 'dependencies:\n  vendor/first: "1.0.0"\n  another/second: "1.0.0"\n')
        with self.assertRaisesRegex(ValueError, 'Conflicting native component name.*another/second.*vendor/first'):
            self.solve([root], imports=imports)

    def test_conditional_versions_remain_alternatives_until_build(self):
        self.candidate('vendor/library', '1.5.0')
        self.candidate('vendor/library', '2.5.0')
        root = self.manifest('app', '''dependencies:
  vendor/library:
    matches:
      - if: "$CONFIG{FEATURE} == True"
        version: "^1.0"
      - if: "$CONFIG{FEATURE} == False"
        version: "^2.0"
''')
        enabled = self.solve([root], {'FEATURE': True})
        disabled = self.solve([root], {'FEATURE': False})
        self.assertIn('/1.5.0/', enabled['source_roots']['vendor__library']['path'] + '/')
        self.assertIn('/2.5.0/', disabled['source_roots']['vendor__library']['path'] + '/')

    def test_backtracking_can_select_older_candidate(self):
        self.candidate('vendor/library', '1.0.0')
        self.candidate('vendor/library', '2.0.0')
        self.candidate('vendor/consumer', '1.0.0', 'dependencies:\n  vendor/library: "^1.0"\n')
        root = self.manifest('app', 'dependencies:\n  vendor/library: "*"\n  vendor/consumer: "1.0.0"\n')
        result = self.solve([root])
        self.assertIn('/1.0.0/', result['source_roots']['vendor__library']['path'] + '/')

    def test_inactive_root_is_not_a_solver_requirement(self):
        self.candidate('vendor/library', '1.0.0')
        active = self.manifest('active', 'dependencies:\n  vendor/library: "^1.0"\n')
        self.manifest('inactive', 'dependencies:\n  vendor/library: "^2.0"\n')
        self.assertEqual(self.solve([active])['selected'], ['vendor/library'])

    def test_transitive_overlay_checks_versions_without_fallback(self):
        key = self.candidate('vendor/library', '1.0.0')
        self.overlays['vendor/library'] = key
        self.candidate('vendor/consumer', '1.0.0', 'dependencies:\n  vendor/library: "^1.0"\n')
        root = self.manifest('app', 'dependencies:\n  vendor/consumer: "1.0.0"\n')
        self.assertEqual(self.solve([root])['selected'], ['vendor/consumer', 'vendor/library'])
        self.candidates[key]['version'] = '2.0.0'
        with self.assertRaises(Exception) as failure:
            self.solve([root])
        self.assertNotIsInstance(failure.exception, AssertionError)

    def test_require_no_is_available_without_link_requirement(self):
        self.candidate('vendor/library', '1.0.0')
        root = self.manifest('app', 'dependencies:\n  vendor/library:\n    version: "1.0.0"\n    require: no\n')
        result = self.solve([root])
        self.assertEqual(result['selected'], ['vendor/library'])
        self.assertEqual(result['manifests'][root['label']]['private'], [])
        self.assertEqual(result['manifests'][root['label']]['public'], [])

    def test_disabled_downloads_ignore_inactive_missing_candidate(self):
        root = self.manifest('app', '''dependencies:
  vendor/unavailable:
    rules:
      - if: "$CONFIG{FEATURE} == True"
''')
        self.assertEqual(self.solve([root], {'FEATURE': False})['selected'], [])
        with self.assertRaises(Exception) as failure:
            self.solve([root], {'FEATURE': True})
        self.assertNotIsInstance(failure.exception, AssertionError)

    def test_raw_enumeration_never_evaluates_kconfig_or_selects_chip(self):
        from idf_component_tools.utils import ComponentWithVersions
        root = self.manifest('app', '''dependencies:
  vendor/library:
    version: "^3.0"
    matches:
      - if: "$CONFIG{UNDEFINED} == True"
        version: "^1.0"
      - if: "target == esp32c6"
        version: "^2.0"
''')
        queries = []
        def esp_idf_versions(source, name, spec='*', target=None):
            queries.append((spec, target))
            return ComponentWithVersions(name=name, versions=[])
        with patch('idf_component_tools.sources.web_service.WebServiceSource.versions', esp_idf_versions):
            result = esp_idf_catalog_scan(dict(manifests=[root], provided={}, builtins=[], download=True))
        self.assertEqual(set(queries), {('^1.0', None), ('^2.0', None), ('^3.0', None)})
        self.assertEqual(result['candidates'], {})

    def test_builtin_component_labels_follow_active_manifest_conditions(self):
        root = self.manifest('app', 'dependencies:\n  freertos:\n    version: "*"\n    rules:\n      - if: "$CONFIG{FEATURE} == True"\n')
        self.assertEqual(self.solve([root], {'FEATURE': True})['resolved_components'], {'espressif/freertos': 'freertos'})
        self.assertEqual(self.solve([root], {'FEATURE': False})['resolved_components'], {})
        catalog = esp_idf_catalog_scan(dict(manifests=[root], provided={}, builtins=['freertos'], download=False))
        self.assertEqual(catalog['identities'], ['espressif/freertos'])

    def test_unreachable_overlay_is_not_loaded_or_queried(self):
        root = self.manifest('app', 'dependencies: {}\n')
        result = esp_idf_catalog_scan(dict(manifests=[root], provided={'vendor/unused': '@unavailable//:idf_component.yml'}, builtins=[], download=False))
        self.assertEqual(result['needed'], {})

    def test_prerelease_query_does_not_disappear_behind_a_stable_only_query(self):
        from idf_component_tools.utils import ComponentWithVersions
        stable = self.manifest('stable', 'dependencies:\n  vendor/library: "*"\n')
        preview = self.manifest('preview', 'dependencies:\n  vendor/library:\n    version: "*"\n    pre_release: true\n')
        queries = []
        def esp_idf_versions(source, name, spec='*', target=None):
            queries.append(bool(source.pre_release))
            return ComponentWithVersions(name=name, versions=[])
        with patch('idf_component_tools.sources.web_service.WebServiceSource.versions', esp_idf_versions):
            esp_idf_catalog_scan(dict(manifests=[stable, preview], provided={}, builtins=[], download=True))
        self.assertEqual(queries, [False, True])

    def test_acquisition_root_name_does_not_change_dependencies_or_local_bindings(self):
        root = self.manifest('app', 'dependencies:\n  vendor/library: "^1.0"\n  sibling:\n    path: ../sibling\n')
        self.manifest('sibling', 'version: "1.0.0"\n')
        results = []
        for name in ['manifest_first', 'manifest_second']:
            results.append(esp_idf_catalog_scan(dict(
                manifests=[dict(root, name=name, key='//app:idf_component.yml')],
                provided={'vendor/library': '@overlay//:idf_component.yml'},
                builtins=[], download=False)))
        self.assertEqual(results[0], results[1])
        local = [item for item in results[0]['needed'].values() if item['kind'] == 'local']
        self.assertEqual(len(local), 1)
        self.assertEqual(local[0]['parent'], '//app:idf_component.yml')

    def test_conditional_override_is_discovered_without_evaluating_kconfig(self):
        root = self.manifest('app', '''dependencies:
  vendor/original: "^1.0"
overrides:
  - vendor/original:
      with:
        vendor/replacement:
          version: "^2.0"
          rules:
            - if: "$CONFIG{UNDEFINED} == True"
''')
        result = esp_idf_catalog_scan(dict(manifests=[root], provided={'vendor/replacement': '@overlay//:idf_component.yml'}, builtins=[], download=False))
        self.assertEqual(result['needed']['vendor/replacement']['kind'], 'provided')

    def test_manifest_override_selects_replacement_before_overlay(self):
        key = self.candidate('vendor/replacement', '2.0.0')
        self.overlays['vendor/replacement'] = key
        root = self.manifest('app', '''dependencies:
  vendor/original: "^1.0"
overrides:
  - vendor/original:
      with:
        vendor/replacement:
          version: "^2.0"
''')
        self.assertEqual(self.solve([root])['selected'], ['vendor/replacement'])

    def test_local_edges_are_explicit_bindings_after_source_relocation(self):
        first = self.candidate('vendor/first', '1.0.0', 'dependencies:\n  vendor/second:\n    path: ../missing-original-directory\n')
        second = self.candidate('vendor/second', '2.0.0', source='local:@@//:second/idf_component.yml')
        self.overlays['vendor/first'] = first
        self.bindings[first] = {'vendor/second|../missing-original-directory': second}
        root = self.manifest('app', 'dependencies:\n  vendor/first: "1.0.0"\n')
        self.assertEqual(self.solve([root])['selected'], ['vendor/first', 'vendor/second'])
        self.bindings.clear()
        with self.assertRaisesRegex(ValueError, 'not bound'):
            self.solve([root])

    def test_git_aliases_use_one_commit_and_keep_reference_constraints(self):
        key = self.candidate('vendor/library', '1.0.0', source='git:https://example.org/library.git:.')
        commit = 'a' * 40
        self.candidates[key].update(kind='git', version=commit, commit=commit, refs=['main', 'v1'], dependencies=[])
        root = self.manifest('app', 'dependencies:\n  vendor/library:\n    git: https://example.org/library.git\n    version: main\n')
        result = self.solve([root])
        self.assertEqual(result['resolved_sources']['vendor/library']['version'], commit)

    def test_git_relative_dependencies_keep_upstream_repository_bindings(self):
        remote = 'https://example.org/monorepo.git'
        commit = 'a' * 40
        first = self.candidate('vendor/first', '1.0.0', 'dependencies:\n  vendor/second:\n    path: ../unavailable-original-path\n', source='git:' + remote + ':.')
        second = self.candidate('vendor/second', '2.0.0', source='git:' + remote + ':second')
        self.candidates[first].update(kind='git', version=commit, commit=commit, refs=['main'],
            dependencies=[dict(name='vendor/second', git=remote, path='second', version=commit)])
        self.candidates[second].update(kind='git', version=commit, commit=commit, refs=[commit], dependencies=[])
        root = self.manifest('app', 'dependencies:\n  vendor/first:\n    git: ' + remote + '\n    version: main\n')
        result = self.solve([root])
        self.assertEqual(result['selected'], ['vendor/first', 'vendor/second'])
        self.assertEqual(result['source_requirements']['vendor__first']['private'], ['vendor__second'])



if __name__ == '__main__':
    unittest.main()
