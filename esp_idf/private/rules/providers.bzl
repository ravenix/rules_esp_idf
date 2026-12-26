"""Declaration and artifact contracts shared by BUILD-owned ESP-IDF stages."""

EspIdfImageInfo = provider("ELF, linker map, converted binary image and validation policy.", fields = {"binary": "Converted image binary artifact.", "elf": "Linked ELF artifact.", "map": "Linker map artifact.", "name": "Image output basename.", "size_policy": "Canonical model artifact containing the size validation policy."})
EspIdfPartitionInfo = provider("Original image Files, selected partition and exact placement evidence.", fields = ["config", "table", "compatibility", "binary", "validation", "model", "elf", "map", "name", "partition", "security"])
EspIdfPackageInfo = provider("Explicit flash package without operator inputs.", fields = ["files", "flasher_args", "sdk_identity", "release", "python_metadata", "purpose"])
EspIdfSecurityInfo = provider("SDK-checked signature, V1 envelope or unsigned-table transform with public evidence, without private handles.", fields = ["binary", "evidence", "public_key", "public_keys", "kind"])
EspIdfSigningKeyInfo = provider("Explicit SDK signing key binding and derived public verification File.", fields = ["key", "public_key", "sdk_identity", "release", "version", "logical_name"])

EspIdfFlashRuntimeInfo = provider("Local operator executable and its complete SDK Python snapshot.", fields = {"executable": "Executable belonging to this SDK contract.", "runfiles": "Runfiles belonging to this SDK contract.", "release": "Release belonging to this SDK contract.", "python_metadata": "Python metadata belonging to this SDK contract.", "host": "Host belonging to this SDK contract.", "python_version": "Python version belonging to this SDK contract.", "lock_runfile": "Lock runfile belonging to this SDK contract.", "environment": "Environment belonging to this SDK contract.", "inherited_environment": "Inherited environment belonging to this SDK contract.", "bootstrap": "Bootstrap belonging to this SDK contract."})

EspIdfToolsetInfo = provider("Execution tools selected from SDK metadata.", fields = ["compiler", "cmake", "ninja", "files", "compiler_files", "environment", "host", "contract"])
EspIdfSdkSourceInfo = provider("Chip-independent SDK source identity, independent of execution platforms.", fields = ["root", "files", "release", "identity"])
EspIdfImportInfo = provider("Explicit CMake component source declaration.", fields = ["name", "identity", "root", "files"])
EspIdfDeclarationInfo = provider("Native BUILD component graph, interpreted after configuration.", fields = ["roots", "nodes", "files", "manifests", "imports"])
EspIdfConfigInfo = provider("BUILD-owned CMake model including resolved project metadata, and immutable image bindings.", fields = ["sdk", "model", "directory", "files", "declarations", "imports", "chip", "project", "catalogs", "cmake_resources", "kconfig_inputs", "kconfig_roots", "native_publication", "file_timestamp", "signing_key", "public_inputs"])

EspIdfCompilationInfo = provider("Execution-generated plan and individually compiled object/archive trees.", fields = {"plan": "Compile/archive recipes and input bindings.", "generated": "Supported generated compilation sources.", "objects": "Object tree produced by individual compiler actions.", "archives": "Component archive tree produced by individual archiver actions.", "index": "Relocatable archive and selected-link metadata."})

EspIdfProjectInfo = provider("Action-free project inputs; name/version are native strings or None until imported CMake resolves them.", fields = ["label", "project_name", "project_version", "project_scope", "directory", "declarations", "imports", "cmake_inputs", "kconfig_roots", "kconfig_inputs", "root", "files", "cmake_target"])
EspIdfPartitionTableInfo = provider("Native semantic table and independently checked deployment bytes.", fields = ["config", "descriptor", "binary", "deployment_binary", "security"])
EspIdfComponentCatalogInfo = provider("Configuration-independent manifest candidate catalog.", fields = ["catalog", "files", "roots", "release", "runtime_key"])
