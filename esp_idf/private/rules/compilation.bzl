"""Expand execution-generated recipes into individual Bazel compile/archive actions."""

load("//esp_idf/toolchains:execution.bzl", "ESP_IDF_EXECUTION_TYPE")
load(":execution_policy.bzl", "ESP_IDF_IMAGE_EXECUTION_REQUIREMENTS")

def _esp_idf_relative(file, directory):
    return file.path[len(directory.path) + 1:]

def _esp_idf_file(files, path):
    if path not in files:
        fail("Compile plan references an undeclared input: " + path)
    return files[path]

def _esp_idf_source_display(file, owner):
    return str(file.owner) if file.owner != None else owner

def _esp_idf_compile_inventory(input_directories, additional_inputs, owner):
    files = {file.path: file for file in additional_inputs["sources"].to_list()}
    source_directories = []
    for key, directory in input_directories.items():
        if key != "plan":
            source_directories.append(directory.directory)
            for file in directory.children:
                files[file.path] = file
    plan = input_directories["plan"]
    sets, bindings, sources, recipes, responses, macro_files = {}, {}, {}, [], {}, {}
    for file in plan.children:
        relative = _esp_idf_relative(file, plan.directory)
        parts = relative.split("/", 2)
        if parts[0] == "inputs":
            sets.setdefault(parts[1], []).append(_esp_idf_file(files, parts[2]))
        elif parts[0] == "bindings":
            bindings.setdefault(parts[1], []).append(parts[2])
        elif parts[0] == "sources":
            sources[parts[1]] = _esp_idf_file(files, parts[2])
        elif parts[0] == "macro_files":
            name, _, path = parts[2].partition("/")
            macro_files.setdefault(parts[1], []).append((name, _esp_idf_file(files, path)))
        elif parts[0] == "compile":
            recipes.append((parts[1], file))
        elif parts[0] == "arguments":
            responses[relative] = file

    # Only translation units need progress displays.
    displays = {file.path: _esp_idf_source_display(file, owner) for file in sources.values()}
    for directory in source_directories:
        prefix = directory.path + "/"
        label = _esp_idf_source_display(directory, owner)
        for file in sources.values():
            if file.path.startswith(prefix):
                displays[file.path] = label + "[" + _esp_idf_relative(file, directory) + "]"
    input_sets = {key: depset(values) for key, values in sets.items()}
    return struct(displays = displays, sources = sources, recipes = recipes, responses = responses, input_sets = input_sets, bindings = bindings, macro_files = macro_files)

def _esp_idf_compile_expansion(template_ctx, *, input_directories, output_directories, tools, additional_inputs, additional_params):
    data = _esp_idf_compile_inventory(input_directories, additional_inputs, additional_params["label"])
    for identity, recipe in data.recipes:
        source = data.sources[identity]
        basename = source.basename.rsplit(".", 1)[0] + ".o"
        output = template_ctx.declare_file("objects/" + identity + "/" + basename, directory = output_directories["objects"])
        arguments = json.decode(additional_params["arguments"]) + ["esp_idf_build_unit", recipe.path, output.path]
        supports = []
        operands = sorted(data.macro_files.get(identity, []))
        for name, file in operands:
            arguments += [name, file.path]
        role = "cxx" if source.extension.lower() in ("cc", "cpp", "cxx") else "cc"

        # Complete legacy toolsets may expose the distribution as a tree. Keep
        # their JSON protocol when a driver cannot be bound to a regular File.
        if role in tools:
            supports = [_esp_idf_file(data.responses, "arguments/compile/" + identity + "/" + name + ".rsp") for name in ("before", "after")]
        template_ctx.run(
            executable = tools["python"],
            arguments = arguments,
            inputs = depset([recipe, source] + supports + [file for _, file in operands], transitive = [data.input_sets[key] for key in data.bindings.get(identity, [])]),
            tools = [tools["runtime"], tools["distribution"]],
            outputs = [output],
            progress_message = "ESP-IDF compile " + data.displays[source.path] + " " + additional_params["label"],
        )

# buildifier: disable=unused-variable
def _esp_idf_archive_expansion(template_ctx, *, input_directories, output_directories, tools, additional_inputs, additional_params):
    plan = input_directories["plan"]
    objects = input_directories["objects"]
    files = {_esp_idf_relative(file, objects.directory): file for file in objects.children}
    members, recipes, responses, member_names = {}, [], {}, {}
    for file in plan.children:
        relative = _esp_idf_relative(file, plan.directory)
        parts = relative.split("/", 2)
        if parts[0] == "members":
            members.setdefault(parts[1], []).append(_esp_idf_file(files, parts[2]))
        elif parts[0] == "member_names":
            index, _, value = parts[2].partition("/")
            name, _, member = value.partition("/")
            member_names.setdefault(parts[1], []).append((int(index), name, _esp_idf_file(files, member)))
        elif parts[0] == "archive":
            recipes.append((parts[1], parts[2][:-5], file))
        elif parts[0] == "arguments":
            responses[relative] = file
    for identity, relative, recipe in recipes:
        output = template_ctx.declare_file(relative, directory = output_directories["archives"])
        arguments = json.decode(additional_params["arguments"]) + ["esp_idf_build_archive", recipe.path, output.path]
        supports = []
        native_members = sorted(member_names.get(identity, []))
        for _, name, member in native_members:
            arguments += [name, member.path]
        if "ar" in tools:
            supports = [_esp_idf_file(responses, "arguments/archive/" + identity + "/command.rsp")]
        template_ctx.run(
            executable = tools["python"],
            arguments = arguments,
            inputs = [recipe] + supports + members.get(identity, []) + [member for _, _, member in native_members],
            tools = [tools["runtime"], tools["distribution"]],
            outputs = [output],
            progress_message = "ESP-IDF archive " + relative + " " + additional_params["label"],
        )

def esp_idf_compilation_actions(ctx, config, plan, generated, sources, objects, archives):
    """Declare templates now; expand only their File bindings after execution.

    Args:
        ctx: Image rule context.
        config: Selected EspIdfConfigInfo.
        plan: Generated recipe and input-binding directory.
        generated: Supported generated source directory.
        sources: Depset of declared SDK and native source Files.
        objects: Output directory for individual object Files.
        archives: Output directory for component archives.
    """
    if not hasattr(ctx.actions, "map_directory"):
        fail("rules_esp_idf requires Bazel >=9.0.2 for individual compile actions")
    execution = ctx.toolchains[ESP_IDF_EXECUTION_TYPE]
    runtime = getattr(execution, "compiler_runtimes", {}).get(config.sdk.runtime_key, execution.runtimes[config.sdk.runtime_key])
    distribution = config.sdk.tools[execution.host]
    tools = {"python": runtime.executable, "runtime": runtime.files, "distribution": getattr(distribution, "compiler_files", distribution.files)}
    compiler = distribution.compiler
    distribution_files = {file.path: file for file in distribution.files.to_list() if not file.is_directory}
    suffix = ".exe" if compiler.path.endswith(".exe") else ""
    stem = compiler.path[:-len(suffix)] if suffix else compiler.path
    if config.sdk.runtime_key in getattr(execution, "response_runtimes", {}) and stem.endswith("gcc"):
        for role, driver in {"cc": "gcc", "cxx": "g++", "ar": "ar"}.items():
            path = stem[:-3] + driver + suffix
            if path in distribution_files:
                tools[role] = distribution_files[path]
    params = {"arguments": json.encode(runtime.arguments), "label": str(ctx.label)}
    environment = {"PYTHONHASHSEED": "0", "SOURCE_DATE_EPOCH": "0", "LC_ALL": "C", "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1"}

    # Preserve the exact CLI of custom runtime entries, including strict ones.
    # Current entries opt into this private, template-wide environment binding;
    # older entries ignore it and execute their unchanged JSON recipe protocol.
    launch = {role: tools[role].path for role in ("cc", "cxx", "ar") if role in tools}
    launch.update({"compile": plan.path + "/compile", "archive": plan.path + "/archive", "arguments": plan.path + "/arguments", "environment": distribution.environment})
    environment["RULES_ESP_IDF_LAUNCH"] = json.encode(launch)
    directories = {"plan": plan, "configuration": config.directory, "generated": generated}
    regular = []
    for file in sources.to_list():
        if file.is_directory:
            directories["sources_" + str(len(directories))] = file
        else:
            regular.append(file)
    ctx.actions.map_directory(
        input_directories = directories,
        additional_inputs = {"sources": depset(regular)},
        output_directories = {"objects": objects},
        tools = tools,
        additional_params = params,
        implementation = _esp_idf_compile_expansion,
        execution_requirements = ESP_IDF_IMAGE_EXECUTION_REQUIREMENTS,
        mnemonic = "EspIdfCompile",
        toolchain = ESP_IDF_EXECUTION_TYPE,
        env = environment,
    )
    ctx.actions.map_directory(
        input_directories = {"plan": plan, "objects": objects},
        output_directories = {"archives": archives},
        tools = tools,
        additional_params = params,
        implementation = _esp_idf_archive_expansion,
        execution_requirements = ESP_IDF_IMAGE_EXECUTION_REQUIREMENTS,
        mnemonic = "EspIdfArchive",
        toolchain = ESP_IDF_EXECUTION_TYPE,
        env = environment,
    )
