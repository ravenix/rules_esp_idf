"""BUILD-only Kconfig adapter over completely provisioned SDK/component inputs."""

import json
import os
from pathlib import Path
import subprocess
import sys


from esp_idf.private.common.quoting import esp_idf_kconfig_quote

def esp_idf_configure(request):
    """Run the SDK's kconfgen over the catalog and current managed Kconfig roots."""
    sdk = Path(request["sdk"])
    work = Path(request["work"])
    work.mkdir(parents=True, exist_ok=True)
    roots = sorted(p for p in (sdk / "components").iterdir() if p.is_dir())
    roots += [Path(p) for p in request.get("component_roots", [])]
    paths, watched = {}, set()
    for kind, key in [
        ("Kconfig", "COMPONENT_KCONFIGS_SOURCE_FILE"),
        ("Kconfig.projbuild", "COMPONENT_KCONFIGS_PROJBUILD_SOURCE_FILE"),
    ]:
        files = sorted({str(root / kind) for root in roots if (root / kind).is_file()})
        attribute = "kconfigs" if kind == "Kconfig" else "project_kconfigs"
        files = sorted(set(files + request.get(attribute, [])))
        target = work / (kind + ".sources")
        target.write_text(
            "".join("source " + esp_idf_kconfig_quote(path) + "\n" for path in files)
        )
        paths[key] = str(target)
        watched.update(files)
    if __package__:
        from .build_system import esp_idf_build_system
    else:
        from build_system import esp_idf_build_system
    backend = esp_idf_build_system(sdk, request.get("build_system", ""))
    renames = sorted(
        {
            str(root / filename)
            for root in roots
            for filename in ("sdkconfig.rename", "sdkconfig.rename." + request["chip"])
            if (root / filename).is_file()
        }
    )
    watched.update(renames)
    environment = dict(
        os.environ,
        COMPONENT_SDKCONFIG_RENAMES=";".join(renames),
        IDF_PATH=str(sdk),
        IDF_TARGET=request["chip"],
        IDF_TOOLCHAIN="gcc",
        IDF_INIT_VERSION=request["version"],
        IDF_VERSION=request["version"],
        IDF_BUILD_V2="1" if backend.name == "v2" else "0",
        IDF_MINIMAL_BUILD="n",
        **paths,
    )
    environment.update(
        IDF_COMPONENT_MANAGER="0",
        IDF_COMPONENT_CHECK_NEW_VERSION="0",
        IDF_SKIP_CHECK_SUBMODULES="1",
    )
    legacy_config = sdk / "tools/kconfig_new/confgen.py"
    generator = (
        [str(legacy_config)]
        if legacy_config.is_file()
        and "import gen_kconfig_doc" in legacy_config.read_text()
        else ["-m", "kconfgen"]
    )
    arguments = [
        sys.executable,
        *generator,
        "--list-separator=semicolon",
        "--kconfig",
        str(sdk / "Kconfig"),
        "--config",
        str(work / "sdkconfig"),
    ]
    outputs = request.get("outputs", {"json": str(work / "sdkconfig.json")})
    for kind, output in outputs.items():
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        arguments += ["--output", kind, output]
    if (sdk / "sdkconfig.rename").is_file():
        arguments += ["--sdkconfig-rename", str(sdk / "sdkconfig.rename")]
    for path in request.get("defaults", []):
        arguments += ["--defaults", path]
        target_defaults = Path(path + "." + request["chip"])
        watched.add(str(target_defaults))
        if target_defaults.is_file():
            arguments += ["--defaults", str(target_defaults)]
    # Recompute from declared defaults rather than retaining a prior candidate.
    (work / "sdkconfig").unlink(missing_ok=True)
    result = subprocess.run(
        arguments, cwd=sdk, env=environment, capture_output=True, text=True
    )
    if result.returncode:
        raise ValueError(
            "Managed-component Kconfig configuration failed:\n"
            + result.stdout
            + result.stderr
        )
    return dict(
        values=json.loads(Path(outputs["json"]).read_text()),
        watched=sorted(watched),
    )
