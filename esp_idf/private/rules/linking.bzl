"""Late-bound linker inputs with stable ELF/map publication."""

load("//esp_idf/toolchains:execution.bzl", "ESP_IDF_EXECUTION_TYPE")
load(":actions.bzl", "esp_idf_build_action")
load(":execution_policy.bzl", "ESP_IDF_IMAGE_EXECUTION_REQUIREMENTS")

# buildifier: disable=unused-variable
def _esp_idf_link_expansion(template_ctx, *, input_directories, output_directories, tools, additional_inputs, additional_params):
    plan = input_directories["plan"]
    files = {file.path: file for file in additional_inputs["native"].to_list()}
    for key, directory in input_directories.items():
        if key not in ["plan", "archives"]:
            for file in directory.children:
                files[file.path] = file
    selected, recipe = [], None
    for file in plan.children:
        relative = file.path[len(plan.directory.path) + 1:]
        if relative == "recipe.json":
            recipe = file
        elif relative.startswith("inputs/"):
            path = relative[len("inputs/"):]
            if path not in files:
                fail("Link plan references an undeclared native input: " + path)
            selected.append(files[path])
    if recipe == None:
        fail("Link plan has no execution recipe")
    outputs = [template_ctx.declare_file(additional_params[field], directory = output_directories["linked"]) for field in ["elf", "map"]]
    template_ctx.run(
        executable = tools["python"],
        arguments = json.decode(additional_params["arguments"]) + ["esp_idf_build_link", recipe.path],
        inputs = depset([recipe] + selected + input_directories["archives"].children, transitive = [additional_inputs["base"]]),
        tools = [tools["runtime"], tools["distribution"]],
        outputs = outputs,
        progress_message = "ESP-IDF link " + additional_params["label"],
    )

def esp_idf_link_actions(ctx, config, native_sources, base, index, source_index, link_source_index, archives, elf, mapfile):
    """Bind native Files selected by BUILD metadata; keep SDK inputs complete.

    Args:
        ctx: Image action owner.
        config: Selected configuration and SDK provider.
        native_sources: Complete native File inventory.
        base: Complete SDK/import/configuration/resource inputs.
        index: Archive selection index.
        source_index: Closed compiler membership/directive index.
        link_source_index: Closed lexical GNU ld reference index.
        archives: Component archive output tree.
        elf: Public regular ELF output.
        mapfile: Public regular map output.
    """
    plan = ctx.actions.declare_directory("_esp_idf_internal/" + ctx.label.name + "/link_plan")
    linked = ctx.actions.declare_directory("_esp_idf_internal/" + ctx.label.name + "/linked")
    esp_idf_build_action(ctx, config, "link_plan", dict(model = config.model.path, directory = config.directory.path, index = index.path, source_index = source_index.path, link_source_index = link_source_index.path, archives = archives.path, output = plan.path, elf = linked.path + "/" + elf.basename, map = linked.path + "/" + mapfile.basename), [config.model, index, source_index, link_source_index], [plan], "EspIdfLinkPlan")
    execution = ctx.toolchains[ESP_IDF_EXECUTION_TYPE]
    runtime = execution.runtimes[config.sdk.runtime_key]
    distribution = config.sdk.tools[execution.host]
    directories = {"plan": plan, "archives": archives}
    regular = []
    for file in native_sources.to_list():
        if file.is_directory:
            directories["native_" + str(len(directories))] = file
        else:
            regular.append(file)
    ctx.actions.map_directory(
        input_directories = directories,
        additional_inputs = {"native": depset(regular), "base": base},
        output_directories = {"linked": linked},
        tools = {"python": runtime.executable, "runtime": runtime.files, "distribution": getattr(distribution, "compiler_files", distribution.files)},
        additional_params = {"arguments": json.encode(runtime.arguments), "label": str(ctx.label), "elf": elf.basename, "map": mapfile.basename},
        implementation = _esp_idf_link_expansion,
        execution_requirements = ESP_IDF_IMAGE_EXECUTION_REQUIREMENTS,
        mnemonic = "EspIdfLink",
        toolchain = ESP_IDF_EXECUTION_TYPE,
        env = {"PYTHONHASHSEED": "0", "SOURCE_DATE_EPOCH": "0", "LC_ALL": "C", "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1"},
    )
    esp_idf_build_action(ctx, config, "link_outputs", dict(linked = linked.path, elf = elf.path, map = mapfile.path), [linked], [elf, mapfile], "EspIdfLinkOutputs")
