"""Indexed declared paths and conservative lexical dependencies.

CMake owns compile contexts. This adapter only records textual edges that those
contexts cannot describe; it never interprets C/C++ conditions or discovers roots.
"""

from bisect import bisect_left
import os
from pathlib import Path
import re


class EspIdfFileInventory:
    def __init__(self, files):
        self.files = frozenset(path.replace(os.sep, "/") for path in files)
        self.ordered = sorted(self.files)
        self.scopes = {}

    def scope(self, directory):
        directory = directory.replace(os.sep, "/")
        prefix = directory.rstrip("/") + "/" if directory != "." else ""
        if prefix not in self.scopes:
            start = bisect_left(self.ordered, prefix)
            end = start
            while end < len(self.ordered) and self.ordered[end].startswith(prefix):
                end += 1
            self.scopes[prefix] = frozenset(self.ordered[start:end])
        return self.scopes[prefix]


class EspIdfTextualInputs:
    def __init__(self, closed=False):
        self.records = {}
        self.reads = 0
        self.bytes_read = 0
        self.closed = closed

    def record(self, path):
        if path not in self.records:
            if self.closed:
                raise ValueError("Source index has no declared textual record: " + path)
            data = Path(path).read_bytes()
            self.reads += 1
            self.bytes_read += len(data)
            quoted = (
                []
                if b"\0" in data or b"include" not in data
                else [
                    os.fsdecode(name)
                    for name in re.findall(
                        rb'^\s*#\s*include\s*"([^"\n]+)"', data, re.M
                    )
                ]
            )
            self.records[path] = [quoted, None, data]
        return self.records[path]

    def quoted(self, path):
        return self.record(path)[0]

    def directives(self, path):
        # Internal lexical record: [quoted, (literal, dynamic), body, linker, lto].
        # LTO states: 0=absent, 1=textual mention, 2=binary GNU LTO payload.
        # Snapshots serialize these fields explicitly in inputs.textual_snapshot.
        record = self.record(path)
        if record[1] is None:
            data = record[2].replace(b"\\\r\n", b"").replace(b"\\\n", b"")
            literals, dynamic = [], False
            possible = (
                (b"#" in data and b"include" in data)
                or b".include" in data
                or b".incbin" in data
            )
            if b"\0" not in data and possible:
                # Preserve literals while replacing comments by whitespace.
                data = re.sub(
                    rb'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|(/\*.*?\*/|//[^\n]*)',
                    lambda match: (
                        b" " + b"\n" * match[0].count(b"\n") if match[1] else match[0]
                    ),
                    data,
                    flags=re.S,
                )
                for include_next, directive in re.findall(
                    rb"^\s*#\s*include(_next)?(?!\w)\s*([^\n]+)", data, re.M
                ):
                    dynamic |= bool(include_next)
                    directive = re.sub(rb"^(?:/\*.*?\*/\s*)+", b"", directive.strip())
                    match = re.match(rb'[<"]([^>"\n]+)[>"]', directive.strip())
                    if match:
                        literals.append(os.fsdecode(match[1]))
                    else:
                        dynamic = True
                for directive in re.findall(
                    rb"^\s*\.(?:include|incbin)\s+([^\n]+)", data, re.M
                ):
                    match = re.match(rb'"([^"\n]+)"', directive.strip())
                    if match:
                        literals.append(os.fsdecode(match[1]))
                    else:
                        dynamic = True
            if len(record) < 4:
                record.append(_esp_idf_linker_directives(record[2]))
            if len(record) < 5:
                record.append((2 if b"\0" in record[2] else 1) if b".gnu.lto_" in record[2] else 0)
            record[1] = (literals, dynamic)
            record[2] = b""  # Release source bodies after producing both projections.
        return record[1]


class EspIdfIncludeGraph:
    def __init__(self, files, textual):
        self.files, self.textual = files, textual
        self.edges, self.closures, self.resolved = {}, {}, {}
        self.basenames = {path.rsplit("/", 1)[-1] for path in files}
        self.searches = {}
        self.search_resolved = {}
        self.visits = 0

    def read_edges(self, path, search):
        key = (path, search)
        if key not in self.edges:
            if path not in self.files:
                raise ValueError("Undeclared compile input: " + path)
            literals, dynamic = self.textual.directives(path)
            resolved = []
            if search not in self.searches:
                self.searches[search] = tuple(
                    os.path.normpath(directory).replace(os.sep, "/")
                    for directory in search
                )
            for name in literals:
                if os.path.isabs(name):
                    raise ValueError(
                        "Absolute textual include is not relocatable: " + name
                    )
                # Compiler-distribution headers are already complete tool inputs.
                # An absent basename cannot resolve in any declared source scope.
                basename = (
                    name.rsplit("/", 1)[-1] if os.sep == "/" else os.path.basename(name)
                )
                if basename not in self.basenames:
                    continue
                lookup = (os.path.dirname(path), search, name)
                if lookup not in self.resolved:
                    self.resolved[lookup] = None
                    ordinary = (
                        all(part not in ("", ".", "..") for part in name.split("/"))
                        and os.sep == "/"
                    )
                    directory = lookup[0]
                    candidate = directory + "/" + name if directory else name
                    if not ordinary:
                        candidate = os.path.normpath(candidate).replace(os.sep, "/")
                    if candidate in self.files:
                        self.resolved[lookup] = candidate
                    else:
                        search_key = (search, name)
                        if search_key not in self.search_resolved:
                            self.search_resolved[search_key] = None
                            for directory in (*self.searches[search], ""):
                                candidate = (
                                    directory + "/" + name
                                    if directory and directory != "."
                                    else name
                                )
                                if not ordinary:
                                    candidate = os.path.normpath(candidate).replace(
                                        os.sep, "/"
                                    )
                                if candidate in self.files:
                                    self.search_resolved[search_key] = candidate
                                    break
                        self.resolved[lookup] = self.search_resolved[search_key]
                candidate = self.resolved[lookup]
                if candidate is not None:
                    resolved.append(candidate)
            self.edges[key] = (tuple(resolved), dynamic)
        return self.edges[key]

    def closure(self, seed, search):
        key = (seed, search)
        if key not in self.closures:
            found, pending, dynamic = set(), [seed], False
            while pending:
                path = pending.pop()
                if path in found:
                    continue
                found.add(path)
                self.visits += 1
                cached = self.closures.get((path, search))
                if cached is not None:
                    found.update(cached[0])
                    dynamic |= cached[1]
                    continue
                children, macro = self.read_edges(path, search)
                dynamic |= macro
                pending.extend(child for child in children if child not in found)
            self.closures[key] = (frozenset(found), dynamic)
        return self.closures[key]

    def roots(self, roots, search):
        # Cache reusable header closures, rather than all source-specific unions.
        found, dynamic = set(), False
        search = tuple(search)
        for path in roots:
            children, macro = self.read_edges(path, search)
            found.add(path)
            dynamic |= macro
            for child in children:
                closure, macro = self.closure(child, search)
                found.update(closure)
                dynamic |= macro
        return found, dynamic

    def scope_closure(self, roots, search):
        # A macro expands the whole scope once. Computing a separate transitive
        # closure for every header here would create quadratic shared work.
        found, pending = set(), list(roots)
        search = tuple(search)
        while pending:
            path = pending.pop()
            if path in found:
                continue
            found.add(path)
            self.visits += 1
            children, _ = self.read_edges(path, search)
            pending.extend(child for child in children if child not in found)
        return frozenset(found)


def _esp_idf_linker_directives(data):
    """Record conservative GNU ld file references without suffix assumptions."""
    if b"\0" in data:
        return [], False
    data = re.sub(rb'/\*.*?\*/|//[^\n]*|^\s*#[^\n]*', b" ", data, flags=re.S | re.M)
    names = []
    opaque = bool(re.search(rb"\b(?:INPUT|GROUP|STARTUP|SEARCH_DIR|AS_NEEDED)\s*\(", data))
    for match in re.finditer(rb"\bINCLUDE\b([^\n]*)", data):
        value = re.match(rb'\s+(?:"([^"\n]+)"|([^\s;{}()]+))', match[1])
        if value:
            names.append(os.fsdecode(value[1] or value[2]))
        else:
            opaque = True
    return names, opaque
