"""Fingerprint target link semantics without executing a foreign compiler.

ELF/archive layouts follow the System V gABI and GNU ar formats. Ignore DWARF,
compiler comments and archive bookkeeping; retain code, relocations, ABI flags,
non-debug symbols, target attributes, headers and specs. This is a compatibility
contract, not a claim of byte-identical libraries or image.
"""

import hashlib
import json
import sys
from functools import lru_cache
from pathlib import Path
from struct import Struct

from elftools.common.exceptions import ELFError
from elftools.construct import ConstructError
from elftools.elf import enums
from elftools.elf.constants import SH_FLAGS, SHN_INDICES
from elftools.elf.structs import ELFStructs


def _esp_idf_framed(parts):
    digest = hashlib.sha256()
    for part in parts:
        # elf/ar-link-contract-v1 frames each part with an unsigned 64-bit length.
        digest.update(len(part).to_bytes(8, "big"))
        digest.update(part)
    return digest.digest()


def _esp_idf_slice(data, offset, size):
    if offset < 0 or size < 0 or offset + size > len(data):
        raise ValueError("Truncated target object/archive")
    return data[offset : offset + size]


def _esp_idf_number(value, values):
    """Keep numeric wire values when pyelftools recognizes an enum name."""
    return values[value] if isinstance(value, str) else value


def _esp_idf_field_offset(layout, name):
    offset = 0
    for field in layout.subcons:
        if field.name == name:
            return offset
        offset += field.sizeof()
    raise ValueError("Missing ELF contract field: " + name)


class EspIdfElfLayout:
    """Library layouts plus scalar readers for measured symbol/relocation hot loops."""

    def __init__(self, bits, little_endian):
        self.structs = ELFStructs(little_endian=little_endian, elfclass=bits)
        self.structs.create_basic_structs()
        # The contract uses generic ELF records, including for ELF64 MIPS.
        # Architecture attributes stay raw bytes rather than decoded values.
        self.structs.create_advanced_structs()
        order = "<" if little_endian else ">"
        formats = {1: "B", 2: "H", 4: "I", 8: "Q"}
        self.symbol_info_offset = _esp_idf_field_offset(self.structs.Elf_Sym, "st_info")
        self.symbol_section_offset = _esp_idf_field_offset(
            self.structs.Elf_Sym, "st_shndx"
        )
        self.relocation_info_offset = _esp_idf_field_offset(
            self.structs.Elf_Rel, "r_info"
        )
        self.symbol_section = Struct(
            order + formats[self.structs.Elf_half("").sizeof()]
        )
        self.relocation_info = Struct(
            order + formats[self.structs.Elf_xword("").sizeof()]
        )
        self.symbol_size = self.structs.Elf_Sym.sizeof()
        self.rel_size = self.structs.Elf_Rel.sizeof()
        self.rela_size = self.structs.Elf_Rela.sizeof()


@lru_cache(maxsize=4)
def _esp_idf_elf_layout(bits, little_endian):
    # At most four immutable geometries per process, never file data or digests.
    return EspIdfElfLayout(bits, little_endian)


class EspIdfElfObject:
    """Read ordinary relocatable ELF structures and expose exact stored bytes."""

    def __init__(self, data):
        # System V gABI e_ident: 16 bytes, EI_CLASS=4 and EI_DATA=5.
        if len(data) < 16 or data[4] not in (1, 2) or data[5] not in (1, 2):
            raise ValueError("Unsupported target ELF class/encoding")
        self.data = data
        self.layout = _esp_idf_elf_layout(32 if data[4] == 1 else 64, data[5] == 1)
        self.structs = self.layout.structs
        self.header = self.structs.Elf_Ehdr.parse(
            _esp_idf_slice(data, 0, self.structs.Elf_Ehdr.sizeof())
        )
        header = self.header
        count, names_index = header["e_shnum"], header["e_shstrndx"]
        stride = self.structs.Elf_Shdr.sizeof()
        if (
            header["e_type"] != "ET_REL"
            or not count
            or not isinstance(names_index, int)
            or names_index >= count
            or header["e_shentsize"] != stride
        ):
            raise ValueError(
                "Only ordinary relocatable target ELF objects are supported"
            )
        self.sections = []
        for index in range(count):
            section = self.structs.Elf_Shdr.parse(
                _esp_idf_slice(data, header["e_shoff"] + index * stride, stride)
            )
            section["sh_type"] = _esp_idf_number(
                section["sh_type"], enums.ENUM_SH_TYPE_BASE
            )
            self.sections.append(section)
        table = self.sections[names_index]
        strings = _esp_idf_slice(data, table["sh_offset"], table["sh_size"])
        self.names = []
        for section in self.sections:
            if section["sh_name"] >= len(strings):
                raise ValueError("Invalid target ELF section name")
            self.names.append(strings[section["sh_name"] :].split(b"\0", 1)[0])

    def stored_content(self, section):
        # Section.data() decompresses payloads and materializes NOBITS zeros.
        # The compatibility contract hashes the original representation.
        return (
            b""
            if section["sh_type"] == enums.ENUM_SH_TYPE_BASE["SHT_NOBITS"]
            else _esp_idf_slice(self.data, section["sh_offset"], section["sh_size"])
        )


class EspIdfElfContract:
    """Normalize project-specific link semantics, then frame the existing digest."""

    def __init__(self, data):
        self.object = EspIdfElfObject(data)
        self.excluded = {
            index
            for index, name in enumerate(self.object.names)
            if not self.object.sections[index]["sh_flags"] & SH_FLAGS.SHF_ALLOC
            and (
                name.startswith(
                    (
                        b".debug",
                        b".zdebug",
                        b".rel.debug",
                        b".rela.debug",
                        b".rel.zdebug",
                        b".rela.zdebug",
                    )
                )
                or name == b".comment"
            )
        }
        self.referenced = self.references()

    def references(self):
        referenced = {}
        for index, section in enumerate(self.object.sections):
            if index in self.excluded:
                continue
            if section["sh_type"] == enums.ENUM_SH_TYPE_BASE["SHT_GROUP"]:
                referenced.setdefault(section["sh_link"], set()).add(section["sh_info"])
            if section["sh_type"] not in (enums.ENUM_SH_TYPE_BASE["SHT_RELA"], enums.ENUM_SH_TYPE_BASE["SHT_REL"]):
                continue
            stride = (
                self.object.layout.rela_size
                if section["sh_type"] == enums.ENUM_SH_TYPE_BASE["SHT_RELA"]
                else self.object.layout.rel_size
            )
            if section["sh_entsize"] != stride or section["sh_size"] % stride:
                raise ValueError("Unsupported target ELF relocation table")
            content = _esp_idf_slice(
                self.object.data, section["sh_offset"], section["sh_size"]
            )
            width = self.object.layout.relocation_info.size
            for position in range(0, len(content), stride):
                # The contract needs only the generic r_info symbol index. Its
                # offset/width come from the library layout, without decoding
                # every relocation into Python containers.
                start = position + self.object.layout.relocation_info_offset
                info = self.object.layout.relocation_info.unpack_from(content, start)[0]
                referenced.setdefault(section["sh_link"], set()).add(
                    # ELF32_R_SYM shifts 8 bits, ELF64_R_SYM shifts 32 (gABI).
                    info >> (8 if width == 4 else 32)
                )
        return referenced

    def content(self, index, section):
        # Read original bytes, never Section.data(): compressed sections and names
        # must not be transformed by a parser's convenience APIs.
        content = bytearray(self.object.stored_content(section))
        if section["sh_type"] not in (enums.ENUM_SH_TYPE_BASE["SHT_SYMTAB"], enums.ENUM_SH_TYPE_BASE["SHT_DYNSYM"]):
            return content
        stride = self.object.layout.symbol_size
        if section["sh_entsize"] != stride or len(content) % stride:
            raise ValueError("Unsupported target ELF symbol table")
        for position in range(0, len(content), stride):
            # Project two raw scalar fields at library-defined offsets. Parsing
            # every symbol's bit fields would dominate complete sysroot scans.
            start = position + self.object.layout.symbol_section_offset
            shndx = self.object.layout.symbol_section.unpack_from(content, start)[0]
            # ELF*_ST_BIND stores the binding in st_info's upper four bits.
            binding = content[position + self.object.layout.symbol_info_offset] >> 4
            if shndx == SHN_INDICES.SHN_XINDEX:
                raise ValueError(
                    "Extended target symbol section indices are unsupported"
                )
            if (
                shndx in self.excluded
                and binding == 0
                and position // stride not in self.referenced.get(index, set())
            ):
                content[position : position + stride] = b"\0" * stride
        return content

    def digest(self):
        header = self.object.header
        identity = (
            _esp_idf_number(header["e_type"], enums.ENUM_E_TYPE),
            _esp_idf_number(header["e_machine"], enums.ENUM_E_MACHINE),
            _esp_idf_number(header["e_version"], enums.ENUM_E_VERSION),
            header["e_flags"],
        )
        parts = [
            b"elf-link-contract-v1",
            self.object.data[:16],
            repr(identity).encode(),
        ]
        for index, section in enumerate(self.object.sections):
            if index in self.excluded:
                continue
            content = self.content(index, section)
            description = (
                section["sh_type"],
                section["sh_flags"],
                section["sh_addr"],
                section["sh_size"] if section["sh_type"] == enums.ENUM_SH_TYPE_BASE["SHT_NOBITS"] else len(content),
                section["sh_link"],
                section["sh_info"],
                section["sh_addralign"],
                section["sh_entsize"],
            )
            parts.extend(
                [self.object.names[index], repr(description).encode(), content]
            )
        return _esp_idf_framed(parts)


def _esp_idf_elf_digest(data):
    try:
        return EspIdfElfContract(data).digest()
    except (ELFError, ConstructError) as error:
        raise ValueError("Invalid target ELF object: " + str(error)) from error


def esp_idf_content_digest(data):
    if data.startswith(b"\x7fELF"):
        return _esp_idf_elf_digest(data)
    if data.startswith(b"!<thin>\n"):
        raise ValueError("Thin target archives require external members")
    if not data.startswith(b"!<arch>\n"):
        return _esp_idf_framed([b"raw-target-file-v1", data])
    return EspIdfArchiveContract(data).digest()


class EspIdfArchiveContract:
    """Ordered members, exact name bytes and ignored archive bookkeeping."""

    def __init__(self, data):
        self.data = data

    def digest(self):
        # GNU/BSD ar: 8-byte global magic, 60-byte member header, even alignment;
        # name[0:16], decimal size[48:58], trailer[58:60]. Keep original bytes.
        parts, strings, offset = [b"ar-link-contract-v1"], b"", 8
        while offset < len(self.data):
            header = _esp_idf_slice(self.data, offset, 60)
            if header[58:] != b"`\n":
                raise ValueError("Invalid target archive header")
            size = int(header[48:58])
            name = header[:16].strip()
            member = _esp_idf_slice(self.data, offset + 60, size)
            offset += 60 + size + size % 2
            if name == b"//":
                strings = member
                continue
            if name in (b"/", b"/SYM64/"):
                # Derived symbol index includes offsets changed by DWARF lengths.
                continue
            if name.startswith(b"#1/"):
                length = int(name[3:])
                name, member = (
                    _esp_idf_slice(member, 0, length).rstrip(b"\0"),
                    member[length:],
                )
            elif name.startswith(b"/") and name[1:].isdigit():
                position = int(name[1:])
                if position >= len(strings):
                    raise ValueError("Invalid target archive long name")
                name = strings[position:].split(b"/\n", 1)[0]
            else:
                name = name.removesuffix(b"/")
            # Names and order affect archive selection; metadata timestamps do not.
            parts.extend([name, esp_idf_content_digest(member)])
        return _esp_idf_framed(parts)


class EspIdfTargetPayload:
    """Declared distribution selection with invocation-local hardlink reuse."""

    def __init__(self, distribution, sysroot_triple, gcc_version):
        self.distribution = Path(distribution)
        self.sysroot_triple = sysroot_triple
        self.gcc_version = gcc_version

    def files(self):
        distribution = self.distribution
        roots = [distribution / self.sysroot_triple, distribution / "picolibc"]
        gcc = distribution / "lib/gcc" / self.sysroot_triple / self.gcc_version
        files = {}
        for root in roots:
            if root.is_dir():
                for path in root.rglob("*"):
                    if path.relative_to(root).parts[0] != "bin" and path.is_file():
                        files[path.relative_to(distribution).as_posix()] = path
        if gcc.is_dir():
            for path in gcc.rglob("*"):
                relative = path.relative_to(gcc)
                if path.is_file() and (
                    relative.parts[0] in ("include", "include-fixed")
                    or path.suffix in (".a", ".o", ".specs", ".ld")
                ):
                    files[path.relative_to(distribution).as_posix()] = path
        if not files:
            raise ValueError("Compiler distribution has no target payload")
        return files

    def digest(self):
        files = self.files()
        # Shared libraries in several multilib paths may be hardlinks/symlinks.
        cache = {}
        parts = []
        for name, path in sorted(files.items()):
            stat = path.stat()
            key = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)
            if key not in cache:
                cache[key] = esp_idf_content_digest(path.read_bytes())
            parts.extend([name.encode("utf-8"), cache[key]])
        return _esp_idf_framed(parts).hex()


def esp_idf_target_digest(distribution, sysroot_triple, gcc_version):
    return EspIdfTargetPayload(distribution, sysroot_triple, gcc_version).digest()


if __name__ == "__main__":
    print(json.dumps(dict(target_digest=esp_idf_target_digest(*sys.argv[1:]))))
