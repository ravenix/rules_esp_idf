"""Current public API, supported URLs, navigation, local links and Mermaid contracts."""

import argparse
import ast
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from urllib.parse import unquote, urlsplit
import unicodedata

from tests.support.paths import esp_idf_module_root


def esp_idf_units(text):
    """Keep whole code fences, prose paragraphs, individual headings/table rows."""
    lines = text.splitlines(keepends=True)
    result, paragraph, fence, start = [], [], [], 1
    def flush():
        if paragraph:
            result.append((start, "text", "".join(paragraph)))
            paragraph.clear()
    for number, line in enumerate(lines, 1):
        if fence:
            fence.append(line)
            if line.strip() == fence[0].strip().split()[0][:3]:
                result.append((start, "code", "".join(fence))); fence = []
            continue
        if line.startswith("```"):
            flush(); start = number; fence = [line]; continue
        if not line.strip():
            flush(); continue
        if re.match(r"(?:- |[0-9]+\. )", line):
            flush(); start = number; paragraph.append(line); continue
        if line.startswith(("#", "|")):
            flush(); result.append((number, "text", line)); continue
        if not paragraph: start = number
        paragraph.append(line)
    flush()
    if fence: raise ValueError("Unclosed code fence at line " + str(start))
    return result


def esp_idf_headings(text):
    counts, result = {}, []
    for line, kind, value in esp_idf_units(text):
        match = re.fullmatch(r"(#{1,6}) (.+)\n?", value) if kind == "text" else None
        if not match: continue
        title = match[2].strip().rstrip("#").strip()
        slug = "".join(c for c in title.lower() if c in "_- " or unicodedata.category(c)[0] in "LNM").replace(" ", "-")
        index = counts.get(slug, 0); counts[slug] = index + 1
        result.append((line, title, slug + ("-" + str(index) if index else ""), len(match[1])))
    return result


def esp_idf_anchors(text):
    anchors = {entry[2] for entry in esp_idf_headings(text)}
    for _, kind, value in esp_idf_units(text):
        if kind == "text":
            prose = re.sub(r"`[^`]*`", "", value)
            anchors.update(re.findall(r'<a\s+(?:id|name)="([^"]+)"', prose))
    return anchors


def esp_idf_address(source, target):
    target = target.strip().split(' "', 1)[0].strip("<>")
    parsed = urlsplit(target)
    if parsed.scheme or target.startswith("//"): return target
    path = (Path(source).parent / unquote(parsed.path)).as_posix() if parsed.path else source
    import posixpath
    return posixpath.normpath(path) + ("#" + unquote(parsed.fragment) if parsed.fragment else "")


def esp_idf_links(text):
    return re.finditer(r"\[[^\]\n]*\]\(([^)\n]+)\)", text)


def esp_idf_diagrams(root):
    result = []
    paths = [root / "README.md", root / "CONTRIBUTING.md", *sorted((root / "docs").rglob("*.md")), *sorted((root / "examples").rglob("*.md"))]
    for path in paths:
        for line, kind, value in esp_idf_units(path.read_text()):
            if kind == "code" and value.startswith("```mermaid\n"):
                result.append(dict(file=str(path.relative_to(root)), line=line, text=value.split("\n", 1)[1].rsplit("```", 1)[0]))
    return result


def esp_idf_link_errors(root, paths):
    errors = []
    for path in paths:
        for line, kind, value in esp_idf_units(path.read_text()):
            if kind == "code": continue
            for link in esp_idf_links(re.sub(r"`[^`]*`", "", value)):
                address = esp_idf_address(str(path.relative_to(root)), link[1])
                if urlsplit(address).scheme: continue
                target, _, fragment = address.partition("#"); destination = root / target
                if not destination.exists():
                    errors.append((str(path.relative_to(root)), line, link[1], "missing file")); continue
                if fragment and destination.suffix == ".md":
                    text = destination.read_text()
                    anchors = esp_idf_anchors(text)
                    if fragment not in anchors: errors.append((str(path.relative_to(root)), line, link[1], "missing anchor"))
    return errors


def esp_idf_entry_point_errors(root, entry_points):
    errors = []
    for name, required in entry_points.items():
        path = root / name
        if not path.is_file():
            errors.append((name, "missing entry page"))
            continue
        missing = set(required) - esp_idf_anchors(path.read_text())
        if missing:
            errors.append((name, sorted(missing)))
    return errors


def esp_idf_public_api_errors(root):
    """Every exported BUILD declaration and provider has an inventory entry."""
    inventory = (root / "docs/reference/esp-idf-api.md").read_text()
    errors = []
    for name in ("defs.bzl", "providers.bzl"):
        module = ast.parse((root / "esp_idf" / name).read_text())
        for node in module.body:
            if not isinstance(node, ast.Assign):
                continue
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.startswith(("esp_idf_", "EspIdf")):
                    if "`" + target.id + "`" not in inventory:
                        errors.append((name, target.id))
    return errors


def esp_idf_topic_errors(root):
    """Current thematic sources must be reachable from the documentation index."""
    pending = ["docs/README.md"]
    visited = set()
    while pending:
        name = pending.pop()
        if name in visited:
            continue
        visited.add(name)
        path = root / name
        if not path.is_file() or path.suffix != ".md":
            continue
        for _, kind, value in esp_idf_units(path.read_text()):
            if kind == "code":
                continue
            for link in esp_idf_links(re.sub(r"`[^`]*`", "", value)):
                address = esp_idf_address(name, link[1])
                if not urlsplit(address).scheme:
                    pending.append(address.partition("#")[0])
    topics = [path for folder in ("docs/reference/build", "docs/reference/cache", "docs/testing")
              for path in (root / folder).rglob("*.md")]
    return sorted(str(path.relative_to(root)) for path in topics
                  if str(path.relative_to(root)) not in visited)


class EspIdfDocumentationTest(unittest.TestCase):
    def setUp(self):
        self.root = esp_idf_module_root()

    def test_public_api_inventory_matches_current_exports(self):
        self.assertFalse(esp_idf_public_api_errors(self.root))

    def test_local_links_and_supported_entry_urls(self):
        paths = [self.root / "AGENTS.md", self.root / "README.md", self.root / "CONTRIBUTING.md", *self.root.joinpath("docs").rglob("*.md"), *self.root.joinpath("examples").rglob("*.md")]
        self.assertFalse(esp_idf_link_errors(self.root, paths))
        entry_points = json.loads((self.root / "tests/documentation/entry_points.json").read_text())
        self.assertTrue(entry_points)
        self.assertTrue(all(anchors and len(anchors) == len(set(anchors))
                            for anchors in entry_points.values()))
        self.assertFalse(esp_idf_entry_point_errors(self.root, entry_points))

    def test_existing_mermaid_blocks_and_current_topic_navigation(self):
        self.assertFalse(esp_idf_topic_errors(self.root))
        for diagram in esp_idf_diagrams(self.root):
            first = diagram["text"].strip().splitlines()[0]
            self.assertIn(first.split()[0], ("flowchart", "sequenceDiagram", "stateDiagram-v2"), diagram)
            self.assertGreater(len(diagram["text"].splitlines()), 2, diagram)
            self.assertNotIn("click ", diagram["text"], diagram)

    def test_checks_detect_missing_api_unreachable_topics_and_anchor_changes(self):
        with tempfile.TemporaryDirectory(prefix="esp-idf-doc-contracts-") as temporary:
            root = Path(temporary)
            (root / "esp_idf").mkdir()
            (root / "docs/reference/build").mkdir(parents=True)
            (root / "esp_idf/defs.bzl").write_text("esp_idf_example = _esp_idf_example\n")
            (root / "esp_idf/providers.bzl").write_text("EspIdfExampleInfo = _EspIdfExampleInfo\n")
            inventory = root / "docs/reference/esp-idf-api.md"
            inventory.write_text("`esp_idf_example` and `EspIdfExampleInfo`\n")
            self.assertEqual(esp_idf_public_api_errors(root), [])
            inventory.write_text("`EspIdfExampleInfo`\n")
            self.assertEqual(esp_idf_public_api_errors(root), [("defs.bzl", "esp_idf_example")])
            topic = root / "docs/reference/build/example.md"
            topic.write_text("# Current contract\n")
            index = root / "docs/README.md"
            index.write_text("[Example](reference/build/example.md)\n")
            self.assertEqual(esp_idf_topic_errors(root), [])
            index.write_text("# Documentation\n")
            self.assertEqual(esp_idf_topic_errors(root), ["docs/reference/build/example.md"])
            urls = {"docs/README.md": ["public-contract"]}
            index.write_text('# Documentation\n\n<a id="public-contract"></a>\n')
            self.assertEqual(esp_idf_entry_point_errors(root, urls), [])
            index.write_text("# Documentation\n")
            self.assertEqual(esp_idf_entry_point_errors(root, urls), [("docs/README.md", ["public-contract"])])
            index.unlink()
            self.assertEqual(esp_idf_entry_point_errors(root, urls), [("docs/README.md", "missing entry page")])

    def test_checks_detect_broken_links_and_fences_and_ignore_example_anchors(self):
        original = '## Example\n\nFull qualifier remains.\n\n```sh\nbazel build //:image\n```\n'
        self.assertIn((5, "code", "```sh\nbazel build //:image\n```\n"), esp_idf_units(original))
        with self.assertRaises(ValueError):
            esp_idf_units(original.rsplit("```", 1)[0])
        with tempfile.TemporaryDirectory(prefix="esp-idf-doc-links-") as temporary:
            root = Path(temporary)
            index, target = root / "index.md", root / "target.md"
            index.write_text('[Missing](missing.md)\n\n[Section](target.md#unknown)\n')
            target.write_text('# Real\n')
            errors = esp_idf_link_errors(root, [index])
            self.assertEqual({row[-1] for row in errors}, {"missing file", "missing anchor"})
            (root / "missing.md").write_text('# Available\n')
            index.write_text(index.read_text().replace('#unknown', '#real'))
            self.assertEqual(esp_idf_link_errors(root, [index]), [])
            index.write_text('[Section](target.md#published-section)\n')
            target.write_text('# Real\n\n<a id="published-section"></a>\n\nCurrent topic.\n')
            self.assertEqual(esp_idf_link_errors(root, [index]), [])
            target.write_text('# Real\n\n```html\n<a id="published-section"></a>\n```\n')
            self.assertEqual([row[-1] for row in esp_idf_link_errors(root, [index])], ["missing anchor"])
            target.write_text('# Real\n\n`<a id="published-section"></a>`\n')
            self.assertEqual([row[-1] for row in esp_idf_link_errors(root, [index])], ["missing anchor"])


def esp_idf_parse_mermaid(root, node, module, dom):
    diagrams = esp_idf_diagrams(root)
    with tempfile.TemporaryDirectory(prefix="esp-idf-mermaid-") as temporary:
        data = Path(temporary) / "diagrams.json"; data.write_text(json.dumps(diagrams))
        subprocess.run([node, str(root / "tests/documentation/mermaid_parser.mjs"), module, dom, str(data)], check=True)


def esp_idf_main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--node"); parser.add_argument("--mermaid-module"); parser.add_argument("--dom-module")
    parser.add_argument("--require-parser", action="store_true")
    options, remaining = parser.parse_known_args()
    if options.require_parser or options.node:
        if not all((options.node, options.mermaid_module, options.dom_module)): parser.error("Explicit node, mermaid-module and dom-module paths are required")
        esp_idf_parse_mermaid(esp_idf_module_root(), options.node, options.mermaid_module, options.dom_module)
    else:
        unittest.main(argv=[__file__, *remaining])


if __name__ == "__main__":
    esp_idf_main()
