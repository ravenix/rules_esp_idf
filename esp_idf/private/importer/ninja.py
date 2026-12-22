"""Read Ninja metadata and normalize paths for native Bazel execution."""

import hashlib
from pathlib import Path
import re
import shlex

if __package__:
    from .common import ESP_IDF_TOKENS
    from .host_tools import esp_idf_split_command
else:  # Direct repository-tool invocation.
    from common import ESP_IDF_TOKENS
    from host_tools import esp_idf_split_command


def esp_idf_logical_lines(text):
    """Ninja joins lines ending in an unescaped dollar, stripping indentation."""
    pending = ""
    for line in text.splitlines():
        line = pending + (line.lstrip() if pending else line)
        dollars = len(line) - len(line.rstrip("$"))
        if dollars % 2:
            pending = line[:-1]
        else:
            yield line
            pending = ""
    if pending:
        raise ValueError("Unterminated Ninja line continuation")


def esp_idf_ninja_words(text, variables=None):
    """Tokenize emitted Ninja paths, including escaped spaces, colons and dollars.

    No shell is involved. Variable-bearing build paths require an adapter rather
    than silently resolving against an ambient environment.
    """
    variables = variables or {}
    esp_idf_words, word = [], ""
    i = 0
    while i < len(text):
        char = text[i]
        if char == "$":
            i += 1
            if i == len(text):
                raise ValueError("Unterminated Ninja escape")
            if text[i] in " $:":
                word += text[i]
            else:
                match = re.match(
                    r"\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*)", text[i:]
                )
                if not match or (match[1] or match[2]) not in variables:
                    raise ValueError("Unsupported Ninja path variable: " + text)
                word += variables[match[1] or match[2]]
                i += len(match[0]) - 1
        elif char.isspace():
            if word:
                esp_idf_words.append(word)
                word = ""
        elif char == ":":
            if word:
                esp_idf_words.append(word)
                word = ""
            esp_idf_words.append(":")
        else:
            word += char
        i += 1
    if word:
        esp_idf_words.append(word)
    return esp_idf_words


def esp_idf_ninja_edges(path):
    edges = []
    variables = {}
    edge = None
    for line in esp_idf_logical_lines(path.read_text()):
        if line.startswith("build "):
            esp_idf_words = esp_idf_ninja_words(line[6:], variables)
            boundary = esp_idf_words.index(":")
            edge = {
                "outputs": [word for word in esp_idf_words[:boundary] if word != "|"],
                "rule": esp_idf_words[boundary + 1],
                "inputs": [],
                "implicit": [],
                "order_only": [],
                "validations": [],
                "variables": {},
            }
            destination = edge["inputs"]
            for item in esp_idf_words[boundary + 2 :]:
                if item == "||":
                    destination = edge["order_only"]
                    continue
                if item == "|@":
                    destination = edge["validations"]
                    continue
                if item == "|":
                    destination = edge["implicit"]
                else:
                    destination.append(item)
            edges.append(edge)
        elif line.startswith("  ") and " = " in line and edge is not None:
            key, value = line.strip().split(" = ", 1)
            # Commands contain Ninja's escaped literal dollar, not path tokens.
            edge["variables"][key] = (
                value.replace("$$", "$").replace("$ ", " ").replace("$:", ":")
            )
        elif line and not line.startswith((" ", "#")):
            edge = None
            if " = " in line:
                key, value = line.split(" = ", 1)
                variables[key] = (
                    value.replace("$$", "$").replace("$ ", " ").replace("$:", ":")
                )
    return edges


def esp_idf_response_arguments(value, depth=0, *, windows=None):
    # Module work bound: allow eight nested response files, then reject cycles/
    # pathological nesting; not a GCC or SDK limit.
    if depth > 8:
        raise ValueError("Recursive compiler response files")
    result = []
    # CMake fragments use native shell quoting. GCC response files use GNU
    # quoting on every OS (including single quotes and escaped backslashes).
    arguments = (
        shlex.split(value) if depth else esp_idf_split_command(value, windows=windows)
    )
    for argument in arguments:
        if argument.startswith("@"):
            response = Path(argument[1:])
            if not response.is_file():
                raise ValueError(
                    "Missing configure-time response file: " + str(response)
                )
            result.extend(
                esp_idf_response_arguments(
                    response.read_text(), depth + 1, windows=windows
                )
            )
        else:
            result.append(argument)
    return result


class EspIdfPaths:
    def __init__(self, roots, aliases=None, owners=None):
        self.tokens = ESP_IDF_TOKENS | set(roots) | set(aliases or {})
        self.owners = owners or {}
        self.build = Path(roots["$GEN"]) if "$GEN" in roots else None
        self.specs = {}
        bindings = [(str(path), token) for token, path in [*roots.items(), *(aliases or {}).items()]]
        # CMake can canonicalize a declared repository root through Bazel's
        # contents-cache symlink during local execution. Recognize only the
        # physical alias of that explicit root; never infer its parent/siblings.
        bindings += [
            (str(Path(path).resolve()), token)
            for path, token in list(bindings)
            if Path(path).is_absolute() and Path(path).exists()
        ]
        self.roots = sorted(
            set(bindings) | {(path.replace("\\", "/"), token) for path, token in bindings},
            key=lambda item: (-len(item[0]), item[0], item[1]),
        )

    def normalize(self, value):
        # Newer SDKs emit modified GCC specs at configure time. Bootloader flags
        # can reference the parent application's file, so capture from the whole
        # import workspace and bind its exact bytes to a content-based output.
        if self.build and value.startswith(("-specs=", "--specs=")):
            esp_idf_option, _, filename = value.partition("=")
            path = Path(filename)
            if path.is_absolute() and path.is_relative_to(self.build.parent):
                if path.suffix != ".specs" or not path.is_file():
                    raise ValueError(
                        "Missing configure-time GCC specs file: " + filename
                    )
                content = path.read_text()
                if self.normalize(content) != content:
                    raise ValueError(
                        "GCC specs contain nonportable import paths: " + filename
                    )
                relative = (
                    "specs/" + hashlib.sha256(content.encode()).hexdigest() + ".specs"
                )
                self.specs[relative] = content
                return esp_idf_option + "=$GEN/" + relative
        # Replace complete root prefixes, including roots embedded in options/lists.
        for root, token in self.roots:
            value = value.replace(root + "\\", token + "/").replace(
                root + "/", token + "/"
            )
            value = re.sub(re.escape(root) + r"(?=$|[;\"\s=])", lambda _: token, value)
        # Native Windows paths become Bazel paths; preserve escaping in ordinary
        # defines/flags. Imported paths always start with a known logical root.
        if "\\" in value and re.match(
            r"^(?:-[IL]|-isystem|--?specs=)?\$[A-Za-z_]", value
        ):
            value = value.replace("\\", "/")
        value = value.replace("/./", "/").removesuffix("/.")
        if (
            re.search(
                r"(?:^|[=;,\"\s]|^-I|^-L|^-isystem)(?:/|[A-Za-z]:[/\\]|\\\\)",
                value,
                re.MULTILINE,
            )
            or "$<" in value
        ):
            raise ValueError("Unmapped absolute path or generator expression: " + value)
        for token in re.findall(r"\$[A-Za-z_][A-Za-z0-9_.+-]*", value):
            if token not in self.tokens:
                raise ValueError("Unknown logical root: " + token)
        return value

    def words(self, value):
        result = []
        for arg in esp_idf_response_arguments(value):
            if not arg.startswith("-fmacro-prefix-map="):
                result.append(self.normalize(arg))
        return result


def esp_idf_command_arguments(edges, script, required=True):
    found = []
    for edge in edges:
        esp_idf_words = esp_idf_split_command(edge["variables"].get("COMMAND", ""))
        for i, word in enumerate(esp_idf_words):
            if word.replace("\\", "/").endswith("/" + script):
                args = esp_idf_words[i + 1 :]
                if "&&" in args:
                    args = args[: args.index("&&")]
                if args not in found:
                    found.append(args)
    if not found and not required:
        return []
    if len(found) != 1:
        raise ValueError(f"Expected one {script} invocation, found {len(found)}")
    return found[0]


def esp_idf_option(args, name):
    if args.count(name) != 1 or args.index(name) + 1 == len(args):
        raise ValueError("Missing/ambiguous generator argument: " + name)
    return args[args.index(name) + 1]


def esp_idf_sdk_owner(path, owners=None):
    # Native SDK subprojects can nest a real component beneath another SDK
    # component directory. Prefer actual registered roots over directory names.
    for root, name in sorted((owners or {}).items(), key=lambda item: -len(item[0])):
        if path == root or path.startswith(root + "/"):
            return name
    if path.startswith("$IDF/components/"):
        return path.split("/")[2]
    return ""
