"""Compiler payload and runtime compatibility checks without Bazel actions."""

import copy
import json
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from esp_idf.private.importer.compiler_contract import (
    esp_idf_content_digest,
    esp_idf_target_digest,
)
from tests.unit.bindings_test import (
    EspIdfRepoPath,
    esp_idf_fail,
    esp_idf_function,
)


class EspIdfCompilerPayloadTest(unittest.TestCase):
    def test_target_files_change_the_contract_but_host_programs_do_not(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paths = [
                "bin/gcc",
                "riscv32-esp-elf/bin/ld",
                "riscv32-esp-elf/include/target.h",
                "lib/gcc/riscv32-esp-elf/15.2/include/builtin.h",
                "lib/gcc/riscv32-esp-elf/15.2/libgcc.a",
                "lib/gcc/riscv32-esp-elf/15.2/cc1",
                "picolibc/include/stdio.h",
            ]
            for name in paths:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("original\n")
            digest = lambda: esp_idf_target_digest(root, "riscv32-esp-elf", "15.2")
            initial = digest()
            for name in (paths[0], paths[1], paths[-2]):
                (root / name).write_text("different host executable\n")
                self.assertEqual(digest(), initial)
            for name in (paths[2], paths[3], paths[4], paths[-1]):
                with self.subTest(name=name):
                    (root / name).write_text("different target payload\n")
                    self.assertNotEqual(digest(), initial)
                    (root / name).write_text("original\n")

    def test_empty_target_payload_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "no target payload"):
                esp_idf_target_digest(temporary, "riscv32-esp-elf", "15.2")


class EspIdfInspectionInputsTest(unittest.TestCase):
    def test_inspection_tracks_complete_bootstrap_without_changing_payload_provenance(self):
        outputs, watched, trees, calls = {}, [], [], []
        metadata = dict(distribution="target", sysroot_triple="triple", gcc_version="version")
        bootstrap = dict(schema=1, python="/bootstrap/bin/python", python_version="3.13",
                         resolution_host="linux-amd64", elf_parser="/packages/elf")
        def execute(arguments, **kwargs):
            calls.append((arguments, kwargs))
            return SimpleNamespace(return_code=0, stdout="3.13\n" if "-c" in arguments else '{"target_digest":"digest"}', stderr="")
        context = SimpleNamespace(
            attr=SimpleNamespace(metadata="/declared/distribution.json", inspector="/module/compiler_contract.py",
                                 _tools="tools", _host_tools="/module/host_tools.py"),
            path=EspIdfRepoPath,
            read=lambda path: json.dumps(bootstrap if str(path)=="tools" else metadata),
            watch=watched.append, watch_tree=lambda path: trees.append(str(path)), execute=execute,
            file=lambda name, content, **kw: outputs.update({name:content}), delete=lambda path: None,
            repo_metadata=lambda **kw: kw,
        )
        namespace = dict(json=SimpleNamespace(decode=json.loads, encode=json.dumps), fail=esp_idf_fail, Label=str,
                         esp_idf_check_host=lambda *args: SimpleNamespace(path_separator=":"),
                         esp_idf_python_interpreter_root=lambda python: python.dirname.dirname)
        for name in ["esp_idf_python_run", "esp_idf_python_tools", "esp_idf_python_check_interpreter"]:
            namespace[name] = esp_idf_function("esp_idf/private/repositories/python_process.bzl", name, namespace)
        inspect = esp_idf_function("esp_idf/private/repositories/compiler_payload.bzl", "_esp_idf_impl", namespace)
        inspect(context)
        self.assertIn("/declared", trees)
        self.assertIn("/packages/elf", trees)
        self.assertIn("/bootstrap", trees)
        self.assertIn(context.attr.inspector, watched)
        self.assertIn(context.attr._host_tools, watched)
        arguments, options = calls[-1]
        self.assertEqual(arguments[:4], ["/bootstrap/bin/python", "-I", "-B", "/module/host_tools.py"])
        self.assertIn("--python-path=/packages/elf", arguments)
        self.assertEqual(arguments[-5:], ["/bootstrap/bin/python", "/module/compiler_contract.py", "/declared/target", "triple", "version"])
        self.assertEqual(json.loads(outputs["payload.json"]), dict(metadata, target_digest="digest"))
        bootstrap["python_version"] = "3.11"
        with self.assertRaisesRegex(ValueError, "declared python_version"):
            inspect(context)



class EspIdfObjectSemanticsTest(unittest.TestCase):
    def elf(
        self,
        code=b"code",
        debug=b"path-a",
        debug_value=1,
        flags=0,
        bits=32,
        order="<",
        reference=None,
        symbol_section=2,
    ):
        names = b"\0.text\0.debug_line_str\0.symtab\0.shstrtab\0.rela.text\0.rel.text\0.group\0.bss\0.target\0"
        elf32 = bits == 32
        symbol = (
            struct.pack(order + "IIIBBH", 0, debug_value, 0, 0, 0, symbol_section)
            if elf32
            else struct.pack(order + "IBBHQQ", 0, 0, 0, symbol_section, debug_value, 0)
        )
        payloads = [b"", code, debug, symbol, names]
        labels = [b"", b".text", b".debug_line_str", b".symtab", b".shstrtab"]
        types = [0, 1, 1, 2, 3]
        sizes = [0, len(code), len(debug), len(symbol), len(names)]
        links, infos, strides = [0, 0, 0, 4, 0], [0] * 5, [0, 0, 0, len(symbol), 0]
        if reference:
            if reference == "group":
                content, kind, label = struct.pack(order + "II", 1, 1), 17, b".group"
            else:
                content = struct.pack(order + ("II" if elf32 else "QQ"), 0, 1)
                if reference == "rela":
                    content += struct.pack(order + ("i" if elf32 else "q"), 0)
                kind, label = (
                    (4, b".rela.text") if reference == "rela" else (9, b".rel.text")
                )
            payloads.append(content)
            labels.append(label)
            types.append(kind)
            sizes.append(len(content))
            links.append(3)
            infos.append(0 if reference == "group" else 1)
            strides.append(4 if reference == "group" else len(content))
        # Exercise NOBITS size and architecture-specific section-type enum values.
        payloads += [b"", b"attributes"]
        labels += [b".bss", b".target"]
        types += [8, 0x70000003]
        sizes += [128, 10]
        links += [0, 0]
        infos += [0, 0]
        strides += [0, 0]
        header_size = 52 if elf32 else 64
        offsets, cursor, body = [], header_size, bytearray()
        for payload in payloads:
            offsets.append(cursor)
            body.extend(payload)
            cursor += len(payload)
        sections = []
        for index, name in enumerate(labels):
            sections.append(
                struct.pack(
                    order + ("IIIIIIIIII" if elf32 else "IIQQQQIIQQ"),
                    names.index(name) if name else 0,
                    types[index],
                    6 if index == 1 else 0,
                    0,
                    offsets[index],
                    sizes[index],
                    links[index],
                    infos[index],
                    1,
                    strides[index],
                )
            )
        ident = (
            b"\x7fELF"
            + bytes([1 if elf32 else 2, 1 if order == "<" else 2, 1])
            + b"\0" * 9
        )
        header = struct.pack(
            order + ("HHIIIIIHHHHHH" if elf32 else "HHIQQQIHHHHHH"),
            1,
            243,
            1,
            0,
            0,
            cursor,
            flags,
            header_size,
            0,
            0,
            40 if elf32 else 64,
            len(sections),
            4,
        )
        return ident + header + body + b"".join(sections)

    def archive(self, members, timestamp=0):
        data = bytearray(b"!<arch>\n")
        for name, content in members:
            header = f"{name + '/':<16}{timestamp:<12}{0:<6}{0:<6}{100644:<8}{len(content):<10}`\n".encode()
            self.assertEqual(len(header), 60)
            data.extend(header + content + (b"\n" if len(content) % 2 else b""))
        return bytes(data)

    def test_debug_paths_and_debug_symbol_values_do_not_change_link_contract(self):
        original = esp_idf_content_digest(self.elf())
        self.assertEqual(
            original,
            esp_idf_content_digest(
                self.elf(debug=b"a much longer host build path", debug_value=12)
            ),
        )
        self.assertNotEqual(
            original, esp_idf_content_digest(self.elf(code=b"different target code"))
        )
        self.assertNotEqual(original, esp_idf_content_digest(self.elf(flags=4)))

    def test_archive_metadata_is_ignored_but_member_order_and_code_are_preserved(self):
        members = [("a.o", self.elf()), ("b.o", self.elf(code=b"other"))]
        original = esp_idf_content_digest(self.archive(members))
        self.assertEqual(
            original, esp_idf_content_digest(self.archive(members, timestamp=1000))
        )
        self.assertNotEqual(
            original, esp_idf_content_digest(self.archive(list(reversed(members))))
        )
        self.assertNotEqual(
            original,
            esp_idf_content_digest(
                self.archive([("a.o", self.elf(code=b"changed")), members[1]])
            ),
        )

    def test_truncated_and_unsupported_objects_fail_closed(self):
        for value in [b"\x7fELF", self.elf()[:-4], b"!<arch>\ninvalid", b"!<thin>\n"]:
            with self.subTest(value=value[:16]), self.assertRaises(ValueError):
                esp_idf_content_digest(value)

    def test_numeric_elf_contracts_match_frozen_v1_digests(self):
        expected = {
            (
                32,
                "<",
                None,
            ): "76bbc2b1de283f8686a83fba76b0c4777a81212d4eafe766a2c7ed26e27516a3",
            (
                32,
                "<",
                "rel",
            ): "72525bf3d56ea122ed2e91a089cb6cf68d4707919718c143648ba97f52983804",
            (
                32,
                "<",
                "rela",
            ): "b64d43425dc453613d4df180d7da41a546928bfe416852484e76f026858dc4e9",
            (
                32,
                "<",
                "group",
            ): "07cde8806248905284494fb9682ec91910ba81beb92c0112f7f8dcd70e998727",
            (
                32,
                ">",
                None,
            ): "e7fa37db6e0c34ac4bd349026f78b44e9f554528e9342e2e890f6d5421a3a708",
            (
                32,
                ">",
                "rel",
            ): "1b7574e8a7579f680c3fd3f4ef83f24465b0f703565c58fb124c3cf6548505b0",
            (
                32,
                ">",
                "rela",
            ): "1cf6ed85e7b524884c10fbcc7ed434e8542d0ca2053957205744e884823811ee",
            (
                32,
                ">",
                "group",
            ): "491f9c93973e4340bdc84a3b522c7ef75b525efd481ffbf8d79112bfac1fb018",
            (
                64,
                "<",
                None,
            ): "1d6c88bb05d497fc3e8d282f8d6ea985bb867c1a521554da7c33229c1dbd8002",
            (
                64,
                "<",
                "rel",
            ): "5ec1da4a0057d6c24497a9c9468c131704b6f3d6124359ce68d3ea8a88cb7418",
            (
                64,
                "<",
                "rela",
            ): "e4bf4a9fb51e5e64c567ff0ec50e6c9d1f1810d1bc7810677ff4f9f130fc5ab5",
            (
                64,
                "<",
                "group",
            ): "d37bd05f157e6efcbae9e1400c833cddac023c9d75bd55a3b9a5599d843226a1",
            (
                64,
                ">",
                None,
            ): "dc5a90e702f2f8d698e89ad46c66ce1cf9d673c3b792d55c7cfdc02989970877",
            (
                64,
                ">",
                "rel",
            ): "2594ffd702b0287b9ca51f99afa73683eba879cbef0a9ec910624f831eddb71f",
            (
                64,
                ">",
                "rela",
            ): "7bb96cca4cdc5405790b37dd9beabb6712ca8d2a18dbad9e165902e3db9c220f",
            (
                64,
                ">",
                "group",
            ): "746ffb54125785c8c5bd817a89fe17780d6da812660b78a9469ddfa1c2714982",
        }
        for (bits, order, reference), digest in expected.items():
            with self.subTest(bits=bits, order=order, reference=reference):
                self.assertEqual(
                    esp_idf_content_digest(
                        self.elf(bits=bits, order=order, reference=reference)
                    ).hex(),
                    digest,
                )

    def test_stored_compression_names_and_generic_mips_preserve_v1_bytes(self):
        # Frozen from the pre-refactoring inspector. Invalid compressed payloads
        # remain raw bytes; decoding them would change the accepted input contract.
        expected = {
            (
                32,
                "<",
            ): "1b43eef8fb4efc7f9a2a69291d5612b16cde989691d09c4e7653182acea5c2ef",
            (
                64,
                ">",
            ): "4a78b51a394a48a01bffac85c74b8d588f515d58d8406f963db08f599252206c",
        }
        for (bits, order), digest in expected.items():
            with self.subTest(bits=bits, order=order):
                data = bytearray(self.elf(bits=bits, order=order, reference="rela"))
                offset = struct.unpack_from(
                    order + ("I" if bits == 32 else "Q"), data, 32 if bits == 32 else 40
                )[0]
                struct.pack_into(
                    order + ("I" if bits == 32 else "Q"),
                    data,
                    offset + (40 if bits == 32 else 64) + 8,
                    0x206,
                )
                data = data.replace(b".target\0", b".targ\xfft\0")
                if bits == 64:
                    struct.pack_into(
                        order + "H", data, 18, 8
                    )  # EM_MIPS, generic v1 r_info.
                self.assertEqual(esp_idf_content_digest(data).hex(), digest)

    def test_retained_relocations_and_group_signatures_keep_debug_symbols(self):
        for bits in (32, 64):
            for order in ("<", ">"):
                for reference in ("rel", "rela", "group"):
                    with self.subTest(bits=bits, order=order, reference=reference):
                        options = dict(bits=bits, order=order, reference=reference)
                        original = esp_idf_content_digest(self.elf(**options))
                        self.assertEqual(
                            original,
                            esp_idf_content_digest(
                                self.elf(debug=b"another path", **options)
                            ),
                        )
                        self.assertNotEqual(
                            original,
                            esp_idf_content_digest(self.elf(debug_value=2, **options)),
                        )
                        with self.assertRaisesRegex(ValueError, "Extended"):
                            esp_idf_content_digest(
                                self.elf(symbol_section=0xFFFF, **options)
                            )

    def test_gnu_bsd_and_duplicate_member_name_contracts(self):
        content = self.elf()
        name = b"a_very_long_member_name.o"

        def member(label, payload):
            return (
                label.ljust(16)
                + b"ignored".ljust(12)
                + b"x".ljust(6)
                + b"y".ljust(6)
                + b"unused".ljust(8)
                + str(len(payload)).encode().ljust(10)
                + b"`\n"
                + payload
                + (b"\n" if len(payload) % 2 else b"")
            )

        plain = (
            b"!<arch>\n"
            + member(b"duplicate.o/", content)
            + member(b"duplicate.o/", b"raw")
        )
        gnu = (
            b"!<arch>\n"
            + member(b"/SYM64/", b"symbol-index")
            + member(b"//", name + b"/\n")
            + member(b"/0", content)
        )
        bsd_name = name + b"\0" * 3
        bsd = b"!<arch>\n" + member(
            b"#1/" + str(len(bsd_name)).encode(), bsd_name + content
        )
        self.assertEqual(esp_idf_content_digest(gnu), esp_idf_content_digest(bsd))
        self.assertNotEqual(
            esp_idf_content_digest(plain),
            esp_idf_content_digest(b"!<arch>\n" + member(b"duplicate.o/", b"raw")),
        )
        self.assertEqual(
            esp_idf_content_digest(gnu).hex(),
            "d42db48fbc8b78fc68ca7374a7544d143eedda1e875de8c3987adf43e92b8aa8",
        )
        self.assertEqual(
            esp_idf_content_digest(plain).hex(),
            "1d62e5c17b40290ed9e5b067c4368ee22edd5e927be02be3e0ceac272f9f97fe",
        )


class EspIdfPythonExecutableTest(unittest.TestCase):
    def test_binary_provider_and_complete_inputs_survive_the_sdk_binding(self):
        runtime_info = object()
        default_info = lambda **kw: kw
        executable = object()
        binary = SimpleNamespace(
            files=["launcher"],
            default_runfiles=SimpleNamespace(files=["stdlib", "native-library", "metadata", "data"]),
            data_runfiles=SimpleNamespace(files=["auxiliary"]),
            files_to_run=executable,
        )
        lock = SimpleNamespace(path="snapshot/requirements.txt")
        bind = esp_idf_function(
            "esp_idf/toolchains/python_tool.bzl", "_esp_idf_impl",
            dict(DefaultInfo=default_info, PyRuntimeInfo=runtime_info, fail=esp_idf_fail, EspIdfPythonActionInfo=lambda **kw: kw,
                 depset=lambda direct=(), transitive=(): list(direct) + [item for group in transitive for item in group]),
        )
        runtime = SimpleNamespace(interpreter="declared-python")
        ctx = SimpleNamespace(attr=SimpleNamespace(binary={default_info: binary, runtime_info: runtime},
                              arguments=["3.12"], host="worker", release="sdk"), file=SimpleNamespace(lock=lock))
        defaults, tool = bind(ctx)
        self.assertIs(tool["executable"], executable)
        self.assertEqual(tool["arguments"], [lock.path, "3.12"])
        self.assertEqual(tool["host"], "worker")
        self.assertEqual(tool["release"], "sdk")
        self.assertEqual(defaults["files"], [lock, "launcher", "stdlib", "native-library", "metadata", "data", "auxiliary"])
        ctx.attr.arguments = []
        self.assertEqual(bind(ctx)[1]["arguments"], [lock.path])
        runtime.interpreter = None
        with self.assertRaisesRegex(ValueError, "hermetic Python interpreter"):
            bind(ctx)

    def test_standard_binary_owns_bootstrap_imports_and_python_version(self):
        from unittest.mock import Mock
        binary, binding = Mock(), Mock()
        declare = esp_idf_function(
            "esp_idf/toolchains/python_tool.bzl", "esp_idf_python_action_tool",
            dict(py_binary=binary, _esp_idf_python_action_binding=binding, Label=str),
        )
        declare(name="tool", main="entry.py", lock="lock.txt", host="worker", release="sdk",
                python_version="3.10", deps=["packages"], arguments=["3.10"], testonly=True)
        definition = binary.call_args.kwargs
        self.assertEqual(definition["python_version"], "3.10")
        self.assertEqual(definition["stamp"], 0)
        self.assertEqual(definition["deps"], ["packages"])
        self.assertEqual(definition["data"], ["lock.txt"])
        self.assertEqual(definition["interpreter_args"], ["-B", "-s"])
        self.assertEqual(definition["config_settings"], {"@rules_python//python/config_settings:bootstrap_impl": "script"})
        self.assertTrue(definition["testonly"])
        self.assertEqual(binding.call_args.kwargs["binary"], ":tool_binary")
        self.assertEqual(binding.call_args.kwargs["arguments"], ["3.10"])


class EspIdfPythonTemplateTest(unittest.TestCase):
    def test_compile_archive_and_producers_forward_binary_runfiles_and_snapshot(self):
        from unittest.mock import Mock

        def file(path):
            return SimpleNamespace(path=path, basename=path.rsplit("/", 1)[-1],
                                   extension=path.rsplit(".", 1)[-1], owner=None)

        def files(values):
            return SimpleNamespace(to_list=lambda: list(values))

        executable = object()
        tools = {"python": executable, "runtime": object(), "distribution": object()}
        prefix = ["snapshot with spaces/lock.txt", "3.12"]
        namespace = dict(json=SimpleNamespace(decode=json.loads), fail=esp_idf_fail, struct=SimpleNamespace,
                         depset=lambda direct=(), transitive=(): files(list(direct) + [item for group in transitive for item in group.to_list()]))
        for name in ["_esp_idf_relative", "_esp_idf_file", "_esp_idf_source_display", "_esp_idf_compile_inventory"]:
            namespace[name] = esp_idf_function("esp_idf/private/rules/compilation.bzl", name, namespace)
        source = file("source/unit.cpp")
        unit = file("objects/objects/id/unit.o")
        unused_header = file("source/unused.h")
        inventory = namespace["_esp_idf_compile_inventory"](
            {"plan": SimpleNamespace(directory=file("plan"), children=[file("plan/sources/id/source/unit.cpp")]),
             "configuration": SimpleNamespace(directory=file("config"), children=[])},
            {"sources": files([source, unused_header])}, "//app:image")
        self.assertEqual(inventory.displays, {source.path: "//app:image"})
        cases = [
            ("compilation", "_esp_idf_compile_expansion", "esp_idf_build_unit",
             ["compile/id/unit.cpp.json", "sources/id/source/unit.cpp", "inputs/set/source/unit.cpp", "bindings/id/set"],
             {"objects": file("objects")}, [source], {}),
            ("compilation", "_esp_idf_archive_expansion", "esp_idf_build_archive",
             ["archive/id/component/library.a.json", "members/id/objects/id/unit.o"],
             {"archives": file("archives")}, [], {"objects": SimpleNamespace(directory=file("objects"), children=[unit])}),
            ("generators", "_esp_idf_generator_expansion", "esp_idf_build_generator",
             ["recipes/id/recipe.json", "inputs/id/source/unit.cpp", "outputs/id/generated/header.h"],
             {"generated": file("generated")}, [source], {}),
        ]
        for module, function, operation, children, outputs, sources, directories in cases:
            with self.subTest(operation=operation):
                context = SimpleNamespace(run=Mock(), declare_file=lambda path, directory: file(directory.path + "/" + path))
                plan = SimpleNamespace(directory=file("plan"), children=[file("plan/" + path) for path in children])
                callback = esp_idf_function("esp_idf/private/rules/" + module + ".bzl", function, namespace)
                callback(context, input_directories=dict(plan=plan, **directories), output_directories=outputs,
                         tools=tools, additional_inputs={"sources": files(sources)},
                         additional_params={"arguments": json.dumps(prefix), "label": "//app:image"})
                arguments = context.run.call_args.kwargs
                self.assertIs(arguments["executable"], executable)
                self.assertEqual(arguments["arguments"][:3], prefix + [operation])
                self.assertEqual(arguments["tools"], [tools["runtime"], tools["distribution"]])
                self.assertEqual(len(arguments["outputs"]), 1)
                if operation == "esp_idf_build_unit":
                    self.assertIn(source, arguments["inputs"].to_list())
                elif operation == "esp_idf_build_archive":
                    self.assertIn(unit, arguments["inputs"])
                else:
                    self.assertIn(source, arguments["inputs"])


class EspIdfPythonConfigurationTest(unittest.TestCase):
    def test_image_contexts_converge_without_changing_worker_or_python_pins(self):
        transition = esp_idf_function(
            "esp_idf/toolchains/python_tool.bzl",
            "_esp_idf_version_impl",
            dict(
                Label=str,
                _ESP_IDF_PYTHON_VERSION="python_version",
                _ESP_IDF_ACTIVE_CONTEXT="active_context",
                ESP_IDF_MACHINE_FLAGS="machine_flags",
                ESP_IDF_C_FLAGS="c_flags",
                ESP_IDF_LIBC="libc",
                esp_idf_cleared_command_selection=lambda: dict(command_package="unset", command_port=""),
                esp_idf_cleared_request=lambda: dict(
                    dependencies="unset", request=False, testonly=False
                ),
            ),
        )
        results = []
        for profile in ["bootloader", "factory", "ota", "unconfigured"]:
            settings = dict(
                active_context=profile,
                machine_flags=["-march=rv32imac"],
                c_flags=["-std=gnu23"],
                libc="newlib",
                worker="linux-arm64",
                package_lock="snapshot",
            )
            results.append(
                dict(
                    settings,
                    **transition(settings, SimpleNamespace(python_version="3.12")),
                )
            )
        self.assertTrue(all(result == results[0] for result in results))
        self.assertEqual(
            results[0],
            dict(
                active_context="//:_unconfigured",
                machine_flags=[],
                c_flags=[],
                libc="",
                worker="linux-arm64",
                package_lock="snapshot",
                python_version="3.12",
                dependencies="unset",
                command_package="unset", command_port="",
                request=False,
                testonly=False,
            ),
        )
        self.assertEqual(
            transition({}, SimpleNamespace(python_version="3.13"))["python_version"],
            "3.13",
        )


class EspIdfCompilerIdentityTest(unittest.TestCase):
    def request(self):
        return dict(
            compiler="gcc",
            triple="riscv32-esp-elf",
            cpu="riscv32",
            abi="ilp32",
            host="linux-amd64",
            manifest_content=json.dumps(
                dict(
                    tools=[
                        dict(
                            name="gcc",
                            versions=[
                                dict(
                                    name="release",
                                    **{
                                        "linux-amd64": dict(sha256="a" * 64),
                                        "linux-arm64": dict(sha256="b" * 64),
                                        "win64": dict(sha256="a" * 64),
                                    },
                                )
                            ],
                        )
                    ]
                )
            ),
            compiler_family=dict(
                compiler="gcc", version="release", triple="riscv32-esp-elf"
            ),
            compiler_inventory={"linux-amd64": "a" * 64, "linux-arm64": "b" * 64},
            tools={
                "gcc": dict(
                    version="release", sha256="a" * 64, download_host="linux-amd64"
                )
            },
        )

    def test_unselected_inventory_is_provenance_not_compatibility(self):
        select = esp_idf_function(
            "esp_idf/private/repositories/compiler_compatibility.bzl",
            "esp_idf_compiler_family",
            dict(fail=esp_idf_fail, json=SimpleNamespace(decode=json.loads)),
        )
        request = self.request()
        baseline = select(request)
        arm = copy.deepcopy(request)
        arm["host"] = "linux-arm64"
        arm["tools"]["gcc"].update(download_host="linux-arm64", sha256="b" * 64)
        self.assertEqual(select(arm), baseline)
        request["compiler_inventory"]["linux-arm64"] = "f" * 64
        self.assertEqual(select(request), baseline)
        legacy = copy.deepcopy(request)
        legacy["compiler_family"]["downloads"] = legacy.pop("compiler_inventory")
        self.assertEqual(select(legacy), baseline)
        request["tools"]["gcc"]["sha256"] = "c" * 64
        with self.assertRaisesRegex(ValueError, "reviewed host inventory"):
            select(request)
        request["compiler_inventory"]["linux-amd64"] = "c" * 64
        with self.assertRaisesRegex(ValueError, "reviewed host inventory"):
            select(request)

    def test_windows_fallback_validates_the_download_host(self):
        select = esp_idf_function(
            "esp_idf/private/repositories/compiler_compatibility.bzl",
            "esp_idf_compiler_family",
            dict(fail=esp_idf_fail, json=SimpleNamespace(decode=json.loads)),
        )
        request = self.request()
        request["host"] = "win-arm64"
        request["tools"]["gcc"]["download_host"] = "win64"
        request["compiler_inventory"] = {"win64": "a" * 64}
        self.assertIsNotNone(select(request))

    def test_semantic_changes_are_not_erased(self):
        select = esp_idf_function(
            "esp_idf/private/repositories/compiler_compatibility.bzl",
            "esp_idf_compiler_family",
            dict(fail=esp_idf_fail, json=SimpleNamespace(decode=json.loads)),
        )
        baseline = select(self.request())
        for field in ["cpu", "abi"]:
            request = self.request()
            request[field] = "different"
            self.assertNotEqual(select(request), baseline)
        for field in ["compiler", "version", "triple"]:
            request = self.request()
            request["compiler_family"][field] = "different"
            with self.assertRaisesRegex(ValueError, "semantic family"):
                select(request)

    def test_payload_libc_and_gcc_version_change_constraint_identity(self):
        namespace = dict(json=SimpleNamespace(encode=json.dumps))
        contract = esp_idf_function(
            "esp_idf/private/repositories/compiler_compatibility.bzl",
            "esp_idf_compiler_contract",
            {},
        )
        key = esp_idf_function(
            "esp_idf/private/repositories/compiler_compatibility.bzl",
            "esp_idf_contract_key",
            namespace,
        )
        metadata = dict(
            gcc_version="15.2",
            sysroot_triple="riscv32-esp-elf",
            libc="picolibc",
            target_digest="a" * 64,
        )
        baseline = key(contract({"version": "release"}, metadata))
        for field in metadata:
            changed = dict(metadata, **{field: "different"})
            self.assertNotEqual(
                key(contract({"version": "release"}, changed)), baseline
            )

    def test_same_release_can_publish_equal_and_different_payload_contracts(self):
        output = {}
        namespace = dict(
            json=SimpleNamespace(decode=json.loads, encode=json.dumps),
            Label=str,
            fail=esp_idf_fail,
        )
        namespace["esp_idf_compiler_contract"] = esp_idf_function(
            "esp_idf/private/repositories/compiler_compatibility.bzl",
            "esp_idf_compiler_contract",
            {},
        )
        namespace["esp_idf_contract_key"] = esp_idf_function(
            "esp_idf/private/repositories/compiler_compatibility.bzl",
            "esp_idf_contract_key",
            namespace,
        )
        metadata = dict(
            gcc_version="15.2",
            sysroot_triple="riscv32-esp-elf",
            libc="picolibc",
            target_digest="a" * 64,
        )
        payloads = {
            "local": metadata,
            "arm": metadata,
            "different": dict(metadata, target_digest="b" * 64),
        }
        ctx = SimpleNamespace(
            name="family",
            attr=SimpleNamespace(
                spec=json.dumps({"version": "release"}), payloads=list(payloads)
            ),
            read=lambda label: json.dumps(payloads[label]),
            file=lambda name, content: output.update({name: content}),
            repo_metadata=lambda **kwargs: kwargs,
        )
        esp_idf_function(
            "esp_idf/private/repositories/compatibility_repositories.bzl",
            "_esp_idf_family_impl",
            namespace,
        )(ctx)
        family = json.loads(output["contracts.json"])
        self.assertEqual(len(family["contracts"]), 2)
        values = []
        exec(
            output["BUILD.bazel"],
            dict(
                package=lambda **kwargs: None,
                exports_files=lambda *args: None,
                constraint_value=lambda **kwargs: values.append(kwargs),
            ),
        )
        self.assertEqual(len(values), 2)
        original_contract = namespace["esp_idf_compiler_contract"](
            {"version": "release"}, metadata
        )
        original_key = namespace["esp_idf_contract_key"](original_contract)
        self.assertEqual(
            family["constraints"][original_key], "@@family//:" + original_key
        )
        ctx.attr = SimpleNamespace(family="family", constraints=["cpu", "chip"])
        ctx.name = "platforms"
        ctx.read = lambda label: json.dumps(family)
        esp_idf_function(
            "esp_idf/private/repositories/compatibility_repositories.bzl",
            "_esp_idf_platform_impl",
            namespace,
        )(ctx)
        platforms = json.loads(output["platforms.json"])
        self.assertEqual(len(platforms), 2)
        self.assertEqual(platforms[original_key]["contract"], original_contract)
        self.assertEqual(
            platforms[original_key]["constraints"],
            ["cpu", "chip", family["constraints"][original_key]],
        )
        # A shortened name must never silently equate different payloads.
        ctx.name = "family"
        ctx.attr = SimpleNamespace(
            spec=json.dumps({"version": "release"}), payloads=list(payloads)
        )
        ctx.read = lambda label: json.dumps(payloads[label])
        namespace["esp_idf_contract_key"] = lambda contract: "forced_collision"
        with self.assertRaisesRegex(ValueError, "identity collision"):
            esp_idf_function(
                "esp_idf/private/repositories/compatibility_repositories.bzl",
                "_esp_idf_family_impl",
                namespace,
            )(ctx)




if __name__ == "__main__":
    unittest.main()
