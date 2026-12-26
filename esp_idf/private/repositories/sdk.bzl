"""SDK source facade without Python, executable-host or image configuration inputs."""

load(":sdk_metadata.bzl", "ESP_IDF_SDK_METADATA_FILE")

def _esp_idf_sdk_repository_impl(ctx):
    release = json.decode(ctx.read(ctx.attr.release))
    if release.get("schema") != 1:
        fail("Unsupported ESP-IDF source release descriptor: " + str(ctx.attr.release))
    source = Label(release["source"])
    if release.get("origin") == "labels":
        # The facade can be queried without traversing original source targets. Observe
        # the original local tree so cached facade metadata cannot hide a changed
        # or invalid local SDK behind the source repository's lazy evaluation.
        ctx.watch_tree(ctx.path(Label(release["sdk_label"])).dirname.realpath)
    prefix = str(source).rsplit(":", 1)[0] + ":"
    identity = "@@" + ctx.name + "//:sdk"
    descriptor_label = "@@" + ctx.name + "//:" + ESP_IDF_SDK_METADATA_FILE
    metadata = dict(release, kind = "esp_idf_sdk", identity = identity, constraints = str(ctx.attr.constraints), runtime = str(ctx.attr.runtime), python_metadata = str(ctx.attr.python_metadata))
    ctx.file(ESP_IDF_SDK_METADATA_FILE, json.encode_indent(metadata) + "\n", executable = False)
    body = "load(" + repr(str(Label("//esp_idf/private/rules:sdk_sources.bzl"))) + ', "esp_idf_sdk_sources", "esp_idf_dependency_group")\n'
    body += "load(" + repr(str(Label("//esp_idf/private/rules:imports.bzl"))) + ', "esp_idf_import_component")\n'
    body += "load(" + repr(str(Label("//esp_idf/private/rules:projects.bzl"))) + ', "esp_idf_import_project")\n'
    body += 'package(default_visibility=["//visibility:public"])\n'

    # This source file is an internal repository-phase protocol, not a user API.
    body += "exports_files(" + repr([ESP_IDF_SDK_METADATA_FILE]) + ', visibility=["//visibility:private"])\n'
    body += "alias(name=\"constraints\", actual=" + repr(str(ctx.attr.constraints)) + ")\n"
    body += "esp_idf_sdk_sources(name=\"sdk\", root=" + repr(str(source)) + ", files=[" + repr(prefix + "sources") + "], release=" + repr(descriptor_label) + ")\n"
    inventory = json.decode(ctx.read(Label(prefix + "source_inventory.json")))
    bootloader = "components/bootloader/subproject/"
    body += "esp_idf_import_project(name=\"bootloader\", cmake_lists=" + repr(prefix + bootloader + "CMakeLists.txt") + ", srcs=" + repr([prefix + path for path in inventory if path.startswith(bootloader)]) + ")\n"
    tee = "components/esp_tee/subproject/"
    if tee + "CMakeLists.txt" in inventory:
        body += "esp_idf_import_project(name=\"tee\", cmake_lists=" + repr(prefix + tee + "CMakeLists.txt") + ", srcs=" + repr([prefix + path for path in inventory if path.startswith(tee)]) + ")\n"

    # Origin: the source repository's complete, declared source_inventory.json.
    # Rationale: a direct native components/<name>/CMakeLists.txt has three segments.
    # Reuse that snapshot instead of reading directories through a local source
    # facade while Bazel refreshes it after a failed SDK validation.
    components = sorted({parts[1]: True for parts in [path.split("/") for path in inventory if path.startswith("components/") and path.endswith("/CMakeLists.txt")] if len(parts) == 3})
    component_body = "load(" + repr(str(Label("//esp_idf/private/rules:imports.bzl"))) + ', "esp_idf_import_component")\npackage(default_visibility=["//visibility:public"])\n'
    for name in components:
        component_body += "esp_idf_import_component(name=" + repr(name) + ", component_name=" + repr(name) + ", sdk_identity=" + repr(identity) + ")\n"
    body += "esp_idf_import_component(all_components=True, name=\"_all_components\", sdk_identity=" + repr(identity) + ", components=" + repr(components) + ", visibility=[\"//visibility:private\"])\n"
    body += 'esp_idf_dependency_group(name="components", deps=[":_all_components"])\n'
    ctx.file("BUILD.bazel", body)
    ctx.file("components/BUILD.bazel", component_body)

    # Optional host libraries consume the existing source provider. Merely
    # generating these declarations does not resolve a runtime or compiler.
    testing_body = "load(" + repr(str(Label("//esp_idf/private/testing:unity.bzl"))) + ', "esp_idf_unity_library", "esp_idf_unity_main")\n'
    testing_body += 'package(default_visibility=["//visibility:public"])\n'
    testing_body += 'esp_idf_unity_library(name="unity", sdk="//:sdk")\n'
    testing_body += 'esp_idf_unity_main(name="unity_main", unity=":unity")\n'
    ctx.file("testing/BUILD.bazel", testing_body)

    # Each command declares exactly its own capabilities. No aggregate dispatcher
    # or source SDK dependency on local executable runtimes is introduced.
    command_body = "load(" + repr(str(Label("//esp_idf/private/commands:flash.bzl"))) + ', "esp_idf_flash_command")\n'
    command_body += 'package(default_visibility=["//visibility:public"])\n'
    command_body += "esp_idf_flash_command(name=\"flash\", sdk=\"//:sdk\", runtime=" + repr(str(ctx.attr.runtime.same_package_label("flash_runtime"))) + ', tags=["manual"])\n'
    command_body += "esp_idf_flash_command(name=\"encrypted-flash\", sdk=\"//:sdk\", encrypted=True, runtime=" + repr(str(ctx.attr.runtime.same_package_label("flash_runtime"))) + ', tags=["manual"])\n'
    command_body = "load(" + repr(str(Label("//esp_idf/private/commands:encrypt.bzl"))) + ', "esp_idf_encrypt_command")\n' + command_body
    command_body += "esp_idf_encrypt_command(name=\"encrypt\", sdk=\"//:sdk\", runtime=" + repr(str(ctx.attr.runtime.same_package_label("encryption_runtime"))) + ', tags=["manual"])\n'
    command_body = "load(" + repr(str(Label("//esp_idf/private/commands:provision.bzl"))) + ', "esp_idf_provision_v1_command")\n' + command_body
    command_body += "esp_idf_provision_v1_command(name=\"provision-v1\", sdk=\"//:sdk\", runtime=" + repr(str(ctx.attr.runtime.same_package_label("provision_runtime"))) + ', tags=["manual"])\n'
    ctx.file("tools/BUILD.bazel", command_body)
    return ctx.repo_metadata(reproducible = release.get("origin") == "catalog")

esp_idf_sdk_repository = repository_rule(implementation = _esp_idf_sdk_repository_impl, attrs = {
    "runtime": attr.label(mandatory = True),
    "python_metadata": attr.label(mandatory = True),
    "release": attr.label(mandatory = True, allow_single_file = True),
    "constraints": attr.label(mandatory = True, allow_single_file = True),
})
