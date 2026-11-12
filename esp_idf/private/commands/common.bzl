"""Shared executable/runfiles adapters for independently bound SDK commands."""

def esp_idf_command_runfile(ctx, file):
    """Return the runfiles key for an explicitly declared command input."""
    path = file.short_path
    return path[3:] if path.startswith("../") else ctx.workspace_name + "/" + path

def esp_idf_command_executable(ctx, runtime):
    """Forward an SDK executable, including its Windows launcher companion.

    Args:
        ctx: Executable command rule context.
        runtime: Command-owned runtime with complete executable/runfiles inputs.

    Returns:
        Executable, optional Windows bootstrap and declared launcher outputs.
    """
    suffix = ".exe" if runtime.executable.basename.endswith(".exe") else ""
    executable = ctx.actions.declare_file(ctx.label.name + suffix)
    ctx.actions.symlink(output = executable, target_file = runtime.executable, is_executable = True)
    outputs = [executable]
    bootstrap = None
    if runtime.bootstrap != None:
        bootstrap = ctx.actions.declare_file(ctx.label.name)
        ctx.actions.symlink(output = bootstrap, target_file = runtime.bootstrap, is_executable = True)
        outputs.append(bootstrap)
    return struct(executable = executable, bootstrap = bootstrap, outputs = outputs)

def esp_idf_command_environment(runtime, values):
    """Freeze command inputs while preserving the runtime's declared environment."""
    environment = dict(runtime.environment)
    environment.update(values)
    return RunEnvironmentInfo(environment = environment, inherited_environment = [key for key in runtime.inherited_environment if key not in values])
