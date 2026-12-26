"""Execute declared native producer DAGs in an isolated, relocatable build tree."""

from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import sys

from esp_idf.private.common.paths import esp_idf_expand
from esp_idf.private.common.serialization import esp_idf_write_json


def esp_idf_execute_producers(recipes, roots, destination, support=None, input_names=None):
    """Run each native multi-output producer once and publish only its outputs."""
    target = Path(destination)
    target.mkdir(parents=True, exist_ok=True)
    roots = dict(roots, **{"$PYTHON": sys.executable})
    environment = dict(os.environ)
    if environment.get("PYTHONPATH"):
        # Runtime import roots are execroot-relative; native commands run in a
        # scratch directory. Preserve the same selected package Files there.
        environment["PYTHONPATH"] = os.pathsep.join(
            os.path.abspath(path) if path else path
            for path in environment["PYTHONPATH"].split(os.pathsep)
        )
    absolute = {key: str(Path(value).absolute()) if key not in ("$PROJECT_NAME", "$PROJECT_VERSION") else value for key, value in roots.items()}
    with tempfile.TemporaryDirectory(prefix="esp-idf-native-") as temporary:
        build = Path(temporary) / "build"
        if support is None:
            shutil.copytree(absolute["$GEN"], build)
        else:
            build.mkdir()
            for relative in support:
                path = build / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(Path(absolute["$GEN"]) / relative, path)
        bindings = dict(absolute, **{"$GEN": str(build)})
        # Native embedding scripts write their DATA_FILE spelling into assembly.
        # Stable relative aliases preserve native bytes across sandbox locations.
        aliases = {}
        for token, path in absolute.items():
            if token in ("$GEN", "$PYTHON", "$CMAKE", "$PROJECT_NAME", "$PROJECT_VERSION"):
                continue
            source = Path(path)
            alias = Path(temporary) / "inputs" / token.removeprefix("$")
            if source.is_file():
                alias /= (input_names or {}).get(token, source.name)
            alias.parent.mkdir(parents=True, exist_ok=True)
            alias.symlink_to(source, target_is_directory=source.is_dir())
            aliases[token] = alias
        pending, completed, visited = dict(recipes), set(), set()
        while pending:
            ready = [(key, recipe) for key, recipe in pending.items() if all(value in completed for value in recipe["dependencies"])]
            if not ready:
                raise ValueError("Cyclic or missing native producer dependencies: " + repr(sorted(pending)))
            for key, recipe in ready:
                identity = tuple(recipe["outputs"])
                if identity not in visited:
                    for logical in identity:
                        path = Path(os.path.abspath(esp_idf_expand(logical, bindings)))
                        if not path.is_relative_to(build):
                            raise ValueError("Native output escapes build directory: " + logical)
                        path.parent.mkdir(parents=True, exist_ok=True)
                    for command in recipe["commands"]:
                        cwd = Path(os.path.abspath(esp_idf_expand(command["cwd"], bindings)))
                        if not cwd.is_relative_to(build):
                            raise ValueError("Native producer working directory escapes build tree: " + command["cwd"])
                        cwd.mkdir(parents=True, exist_ok=True)
                        relative = dict(bindings)
                        relative.update({token: os.path.relpath(path, cwd) for token, path in aliases.items()})
                        relative["$GEN"] = os.path.relpath(build, cwd)
                        argv = [esp_idf_expand(command["argv"][0], bindings)] + [esp_idf_expand(value, relative) for value in command["argv"][1:]]
                        command_environment = environment
                        if command["argv"][0] == "$PYTHON" and len(argv) > 1 and not argv[1].startswith("-"):
                            mode = ["--timestamp", str(command["file_timestamp"])] if "file_timestamp" in command else ["--script"]
                            argv = [sys.executable, "-m", "esp_idf.private.runtime.producers", *mode, *argv[1:]]
                            python_paths = environment.get("PYTHONPATH", "").split(os.pathsep) if environment.get("PYTHONPATH") else []
                            python_paths += [os.path.abspath(path or ".") for path in sys.path]
                            command_environment = dict(environment, PYTHONPATH=os.pathsep.join(dict.fromkeys(python_paths)))
                        result = subprocess.run(argv, cwd=cwd, env=command_environment)
                        if result.returncode:
                            raise ValueError("Native producer failed for " + key + ": " + str(result.returncode))
                    for logical in identity:
                        source = Path(esp_idf_expand(logical, bindings))
                        if not source.is_file() or source.is_symlink() or not source.resolve().is_relative_to(build):
                            raise ValueError("Native producer did not create a regular output: " + logical)
                        output = target / logical.removeprefix("$GEN/")
                        output.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(source, output)
                    visited.add(identity)
                completed.update(identity)
                for logical in identity:
                    pending.pop(logical, None)


def esp_idf_generator_action(spec, destination):
    """Execute one projected group; unrelated recipes/models are not inputs."""
    os.environ.update(spec["tool_environment"])
    if "publication_index" in spec:
        esp_idf_write_json(Path(destination) / "index.json", dict(schema=2, artifacts=spec["publication_index"]))
    elif "copies" in spec:
        for relative, source in spec["copies"].items():
            target = Path(destination) / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    else:
        esp_idf_execute_producers(spec["recipes"], spec["execution_roots"], destination, spec["support"], spec.get("input_names"))


def esp_idf_timestamped_script(timestamp, script, arguments):
    """Preserve a script's declared import directory, with optional UTC metadata."""
    from contextlib import nullcontext
    import datetime
    import runpy
    from unittest.mock import patch

    if timestamp is not None and (type(timestamp) is not int or timestamp < 0):
        raise ValueError("Native file timestamp must be nonnegative UTC Unix seconds")
    original_datetime = datetime.datetime

    class EspIdfUtcDatetime(original_datetime):
        @classmethod
        def fromtimestamp(cls, value, tz=None):
            result = original_datetime.fromtimestamp(value, tz or datetime.timezone.utc)
            return result if tz else result.replace(tzinfo=None)

    previous = sys.argv, sys.path[:]
    try:
        sys.argv = [script, *arguments]
        sys.path.insert(0, str(Path(script).absolute().parent))
        ctime = patch("os.path.getctime", return_value=timestamp) if timestamp is not None else nullcontext()
        utc = patch("datetime.datetime", EspIdfUtcDatetime) if timestamp is not None else nullcontext()
        with ctime, utc:
            runpy.run_path(script, run_name="__main__")
    finally:
        sys.argv, sys.path[:] = previous


if __name__ == "__main__":
    if sys.argv[1] == "--timestamp":
        esp_idf_timestamped_script(int(sys.argv[2]), sys.argv[3], sys.argv[4:])
    elif sys.argv[1] == "--script":
        esp_idf_timestamped_script(None, sys.argv[2], sys.argv[3:])
    else:
        raise ValueError("Unsupported native script adapter mode")
