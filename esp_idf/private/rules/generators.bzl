"""Expand independent native producer closures into separately cached actions."""

load("//esp_idf/toolchains:execution.bzl", "ESP_IDF_EXECUTION_TYPE")
load(":actions.bzl", "esp_idf_build_action")
load(":embedded.bzl", "esp_idf_configuration_declarations")
load(":execution_policy.bzl", "ESP_IDF_IMAGE_EXECUTION_REQUIREMENTS")

def _esp_idf_generator_expansion(template_ctx, *, input_directories, output_directories, tools, additional_inputs, additional_params):
    files = {file.path: file for file in additional_inputs["sources"].to_list()}
    for name, tree in input_directories.items():
        if name != "plan":
            files.update({file.path: file for file in tree.children})
    recipes, inputs, outputs = {}, {}, {}
    for file in input_directories["plan"].children:
        relative = file.path[len(input_directories["plan"].directory.path) + 1:]
        kind, identity, path = relative.split("/", 2)
        if kind == "recipes":
            recipes[identity] = file
        elif kind == "inputs":
            if path not in files:
                fail("Native producer references an undeclared input: " + path)
            inputs.setdefault(identity, []).append(files[path])
        elif kind == "outputs":
            outputs.setdefault(identity, []).append(template_ctx.declare_file(path, directory = output_directories["generated"]))
    for identity, recipe in recipes.items():
        template_ctx.run(
            executable = tools["python"],
            arguments = json.decode(additional_params["arguments"]) + ["esp_idf_build_generator", recipe.path, output_directories["generated"].path],
            inputs = [recipe] + inputs.get(identity, []),
            tools = [tools["runtime"], tools["distribution"]],
            outputs = outputs[identity],
            progress_message = "ESP-IDF native producer " + identity + " " + additional_params["label"],
        )

def esp_idf_generator_actions(ctx, configuration, sources, nodes, roots, generated, stage = "compile"):
    """Plan late producer closures without making model contents analysis inputs.

    Args:
        ctx: Image action owner.
        configuration: Selected immutable build configuration.
        sources: Complete declared source File inventory.
        nodes: Native declarations without File-valued configuration fields.
        roots: Explicit image component roots.
        generated: Output tree of independently generated regular Files.
        stage: Select compile, layout or publication artifact demand.
    """
    plan = ctx.actions.declare_directory("_esp_idf_internal/" + ctx.label.name + ("/" + stage + "_generator_plan"))
    selection = esp_idf_configuration_declarations(nodes, roots)
    values = dict(model = configuration.model.path, directory = configuration.directory.path, output = plan.path, nodes = selection.nodes, roots = selection.roots, stage = stage)
    if stage == "publication" and getattr(configuration, "file_timestamp", -1) >= 0:
        values["file_timestamp"] = configuration.file_timestamp

    # The planner serializes paths from the model. Actual producers below bind
    # the complete original Files; their bytes are not planner inputs.
    esp_idf_build_action(ctx, configuration, "generator_plan", values, configuration.files.to_list(), [plan], "EspIdfGeneratorPlan")
    execution = ctx.toolchains[ESP_IDF_EXECUTION_TYPE]
    runtime = execution.runtimes[configuration.sdk.runtime_key]
    distribution = configuration.sdk.tools[execution.host]
    directories, regular = {"plan": plan, "configuration": configuration.directory}, []
    for file in sources.to_list():
        if file.is_directory:
            directories["sources_" + str(len(directories))] = file
        else:
            regular.append(file)
    ctx.actions.map_directory(
        input_directories = directories,
        additional_inputs = {"sources": depset(regular)},
        output_directories = {"generated": generated},
        tools = {"python": runtime.executable, "runtime": runtime.files, "distribution": distribution.files},
        additional_params = {"arguments": json.encode(runtime.arguments), "label": str(ctx.label)},
        implementation = _esp_idf_generator_expansion,
        execution_requirements = ESP_IDF_IMAGE_EXECUTION_REQUIREMENTS,
        mnemonic = "EspIdfGenerateSources",
        toolchain = ESP_IDF_EXECUTION_TYPE,
        env = {"PYTHONHASHSEED": "0", "SOURCE_DATE_EPOCH": "0", "LC_ALL": "C", "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1"},
    )

def esp_idf_publication_generators(ctx, configuration):
    """Register demand-driven output trees, including an empty publication index."""
    sources = depset(configuration.cmake_resources.keys() + getattr(configuration, "public_inputs", []), transitive = [configuration.sdk.files] + [item.files for item in configuration.imports.values()] + [item.files for item in configuration.catalogs.values()] + ([configuration.project.files] if configuration.project else []))
    esp_idf_generator_actions(ctx, configuration, sources, {}, [], configuration.native_publication, stage = "publication")
