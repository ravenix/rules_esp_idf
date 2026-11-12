"""Complete input roots for rules_python's selected interpreter layouts."""

def esp_idf_python_version(version):
    """Validate an explicitly configured interpreter major/minor version.

    Args:
        version: Declared interpreter or SDK-series major.minor string.

    Returns:
        The validated string without guessing or normalization.
    """
    parts = version.split(".")
    if len(parts) != 2 or any([not part.isdigit() for part in parts]):
        fail("Python version must be an explicit major.minor: " + repr(version))
    return version

def esp_idf_python_interpreter_root(python):
    """Return the interpreter distribution, including stdlib, data and native libs."""
    executable = python.realpath

    # rules_python's Windows executable lives at the distribution root; Unix
    # interpreters live in bin/. Resolve the selected executable, never PATH.
    return executable.dirname if executable.basename.endswith(".exe") else executable.dirname.dirname

def esp_idf_python_package_root(repository):
    """Return the native import root behind the public wheel API adapter."""
    return "@" + repository + "//:site-packages"

def esp_idf_python_package_target(root):
    """Return the public native Python target for a canonical package root."""
    return root.rsplit(":", 1)[0] + ":pkg" if type(root) == "string" else root.same_package_label("pkg")

def esp_idf_python_package_executable(root, name):
    """Return a wheel-owned executable label, including the caller's OS suffix."""
    return root.same_package_label("bin/" + name)
