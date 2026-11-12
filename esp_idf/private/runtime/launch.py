"""Small per-process compiler/archive adapter; SDK policy is checked by the generated entry."""

import os
from pathlib import Path
import subprocess


def esp_idf_driver(compiler, tool):
    suffix = ".exe" if compiler.endswith(".exe") else ""
    stem = compiler[: -len(suffix)] if suffix else compiler
    if not stem.endswith("gcc"):
        raise ValueError("Expected an SDK GCC executable: " + compiler)
    return stem[:-3] + tool + suffix


def esp_idf_unit_arguments(spec, identity_digest=None):
    import hashlib

    before = [
        *spec["options"],
        *("-I" + path for path in spec["includes"]),
        *("-D" + value.strip() for value in spec["defines"]),
        "-no-canonical-prefixes",
        "-fno-canonical-system-headers",
        "-Wno-builtin-macro-redefined",
        '-D__DATE__="redacted"',
        '-D__TIME__="redacted"',
        '-D__TIMESTAMP__="redacted"',
    ]
    after = [
        "-ffile-prefix-map=" + spec["sdk"] + "=/IDF",
        "-fdebug-prefix-map=" + spec["configuration"] + "=/IDF_BUILD",
        "-frandom-seed="
        + (identity_digest or hashlib.sha256(spec["identity"].encode()).hexdigest()),
        "-c",
        str(Path(spec["source"])),
        "-o",
        str(Path(spec["output"])),
    ]
    return before, after


def esp_idf_run(compiler, output, arguments, environment):
    os.environ.update(environment)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(Path(compiler).absolute()), *arguments], check=True)


def esp_idf_unit_action(spec):
    compiler = spec["compiler"]
    if Path(spec["source"]).suffix.lower() in (".cc", ".cpp", ".cxx"):
        compiler = esp_idf_driver(compiler, "g++")
    before, after = esp_idf_unit_arguments(spec)
    esp_idf_run(
        compiler,
        spec["output"],
        [*before, "-ffile-prefix-map=" + str(Path.cwd()) + "=.", *after],
        spec["tool_environment"],
    )


def esp_idf_archive_action(spec):
    esp_idf_run(
        esp_idf_driver(spec["compiler"], "ar"),
        spec["output"],
        ["rcsD", str(Path(spec["output"])), *spec["members"]],
        spec["tool_environment"],
    )


def esp_idf_response_action(operation, output, compiler, support, environment):
    # Entry bindings refer to declared tool/argument artifacts. The recipe stays
    # an input for JSON-only custom runtimes; this path does not interpret it.
    if operation == "build_unit":
        before, after = support
        command = [
            "@" + before,
            "-ffile-prefix-map=" + str(Path.cwd()) + "=.",
            "@" + after,
        ]
    else:
        (response,) = support
        command = ["@" + response]
    esp_idf_run(compiler, output, command, environment)
