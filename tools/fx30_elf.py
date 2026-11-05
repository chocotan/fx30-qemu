# Adapted from a7c2-re HEVC ELF storage helper (MIT); see SOURCES.md.
"""Offline, append-only ELF64 storage prototype. Never loads the input ELF.

Only little-endian AArch64/x86_64 ET_DYN with section headers and conventional
DT_RELA + DT_RELACOUNT are supported. New pointer slots belong to RW chunks.
The parent patcher owns all changes to old tables, code and semantic consumers.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import struct
from typing import Sequence

EH = struct.Struct("<16sHHIQQQIHHHHHH")
PH = struct.Struct("<IIQQQQQQ")
SH = struct.Struct("<IIQQQQIIQQ")
DYN = struct.Struct("<qQ")
RELA = struct.Struct("<QQq")
PT_LOAD, PT_DYNAMIC, PT_PHDR = 1, 2, 6
DT_RELA, DT_RELASZ, DT_RELAENT, DT_RELACOUNT = 7, 8, 9, 0x6FFFFFF9
DT_INIT = 12
INIT_CODE, INIT_FIXUPS = '_elf_init_code', '_elf_init_fixups'
INIT_CODE_SIZE = 80
PERMISSIONS = {"R": 4, "RW": 6, "RX": 5}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def align(value: int, alignment: int) -> int:
    if alignment <= 0 or alignment & (alignment - 1):
        raise ValueError("alignment must be a positive power of two")
    return (value + alignment - 1) & -alignment


def _range(start: int, size: int, limit: int) -> None:
    if start < 0 or size < 0 or start + size > limit:
        raise ValueError("ELF range is out of bounds")


class Elf:
    """Small checked reader; all tuples retain the ELF ABI field ordering."""

    def __init__(self, data: bytes):
        self.data = data
        _range(0, EH.size, len(data))
        self.e = EH.unpack_from(data)
        e = self.e
        if (e[0][:7] != b"\x7fELF\x02\x01\x01" or e[1] != 3 or e[2] not in (62, 183)
                or e[3] != 1 or e[8] != EH.size or e[9] != PH.size
                or not 0 < e[10] < 0xFFFF or e[11] != SH.size
                or not 0 < e[13] < e[12] < 0xFF00):
            raise ValueError("requires sectioned little-endian ELF64 AArch64/x86_64 ET_DYN")
        _range(e[5], e[10] * PH.size, len(data))
        _range(e[6], e[12] * SH.size, len(data))
        self.ph = [PH.unpack_from(data, e[5] + i * PH.size) for i in range(e[10])]
        self.sh = [SH.unpack_from(data, e[6] + i * SH.size) for i in range(e[12])]
        self.loads = [h for h in self.ph if h[0] == PT_LOAD]
        if not self.loads or self.loads != sorted(self.loads, key=lambda h: h[3]):
            raise ValueError("LOADs must exist and be ordered by VA")
        for h in self.ph:
            _range(h[2], h[5], len(data))
            _range(h[3], h[6], 1 << 64)
            if h[0] == PT_LOAD:
                if h[5] > h[6] or h[1] & 3 == 3 or h[7] < 1:
                    raise ValueError("invalid LOAD or writable executable LOAD")
                align(0, h[7])
                if h[2] % h[7] != h[3] % h[7]:
                    raise ValueError("LOAD offset/VA alignment mismatch")
        if self.loads[0][2:4] != (0, 0) or self.loads[0][5] < EH.size:
            raise ValueError("requires a zero-based first LOAD covering the ELF header")
        for a, b in zip(self.loads, self.loads[1:]):
            if a[3] + a[6] > b[3]:
                raise ValueError("overlapping original LOAD memory ranges")
        for s in self.sh:
            if s[1] != 8:
                _range(s[4], s[5], len(data))
        names = self.sh[e[13]]
        strings = data[names[4]:names[4] + names[5]]
        self.names = []
        for s in self.sh:
            if s[0] >= len(strings) or strings.find(b"\0", s[0]) < 0:
                raise ValueError("invalid section name")
            self.names.append(strings[s[0]:strings.index(0, s[0])].decode("ascii"))
        dynamics = [h for h in self.ph if h[0] == PT_DYNAMIC]
        if len(dynamics) != 1 or dynamics[0][5] % DYN.size:
            raise ValueError("requires exactly one conventional PT_DYNAMIC")
        self.dynamic = dynamics[0]
        if self.file_offset(self.dynamic[3], self.dynamic[5]) != self.dynamic[2]:
            raise ValueError("PT_DYNAMIC mapping mismatch")
        self.tags = {}
        self.dynamic_entries = []
        for off in range(self.dynamic[2], self.dynamic[2] + self.dynamic[5], DYN.size):
            tag, val = DYN.unpack_from(data, off)
            self.dynamic_entries.append((off, tag, val))
            if tag == 0:
                break
            if tag in (DT_RELA, DT_RELASZ, DT_RELAENT, DT_RELACOUNT) and tag in self.tags:
                raise ValueError("duplicate dynamic relocation tag")
            self.tags[tag] = (off, val)
        else:
            raise ValueError("unterminated dynamic table")
        # shortcut: conventional RELA only; add packed/REL/RELR support only with a new canary.
        if any(t in self.tags for t in (17, 18, 19, 22, 35, 36, 37,
                                       0x6000000F, 0x60000010, 0x60000011, 0x60000012)):
            raise ValueError("REL, RELR, packed relocations and text relocations are unsupported")
        if self.tags.get(30, (0, 0))[1] & 4:
            raise ValueError("DT_TEXTREL is unsupported")
        if any(t not in self.tags for t in (DT_RELA, DT_RELASZ, DT_RELAENT, DT_RELACOUNT)):
            raise ValueError("requires DT_RELA/RELASZ/RELAENT/RELACOUNT")
        self.relative_type = {62: 8, 183: 1027}[e[2]]
        self.rela_va = self.tags[DT_RELA][1]
        self.rela_size = self.tags[DT_RELASZ][1]
        self.relative_count = self.tags[DT_RELACOUNT][1]
        if self.tags[DT_RELAENT][1] != RELA.size or self.rela_size % RELA.size:
            raise ValueError("invalid RELA entry size")
        self.rela_off = self.file_offset(self.rela_va, self.rela_size)
        self.rela_bytes = data[self.rela_off:self.rela_off + self.rela_size]
        if self.relative_count > self.rela_size // RELA.size:
            raise ValueError("RELACOUNT exceeds RELASZ")
        for i, (_, info, _) in enumerate(RELA.iter_unpack(self.rela_bytes)):
            if (i < self.relative_count) != (info == self.relative_type):
                raise ValueError("RELACOUNT must describe exactly the leading symbol-free RELATIVE prefix")
        candidates = [i for i, s in enumerate(self.sh)
                      if s[1] == 4 and (s[3], s[4], s[5]) ==
                      (self.rela_va, self.rela_off, self.rela_size)]
        if len(candidates) != 1:
            raise ValueError("requires one section matching the dynamic RELA table")
        self.rela_section = candidates[0]
        if not any(h[1] & 2 and h[3] <= self.dynamic[3]
                   and self.dynamic[3] + self.dynamic[5] <= h[3] + h[5] for h in self.loads):
            raise ValueError("dynamic metadata must be in an existing writable LOAD")

    def file_offset(self, va: int, size: int = 1) -> int:
        matches = [h[2] + va - h[3] for h in self.loads
                   if h[3] <= va and va + size <= h[3] + h[5] and size >= 0]
        if len(matches) != 1:
            raise ValueError("VA is not uniquely file-backed by a LOAD")
        return matches[0]

    def mapped(self, va: int) -> bool:
        return any(h[3] <= va < h[3] + h[6] for h in self.loads)

    def summary(self) -> dict:
        types = {}
        for _, info, _ in RELA.iter_unpack(self.rela_bytes):
            kind = str(info & 0xFFFFFFFF)
            types[kind] = types.get(kind, 0) + 1
        protected = [(0, EH.size), (self.e[5], self.e[5] + self.e[10] * PH.size),
                     (self.e[6], self.e[6] + self.e[12] * SH.size)]
        protected += [(s[4], s[4] + s[5]) for s in self.sh if s[1] != 8 and s[5]]
        protected += [(h[2], h[2] + h[5]) for h in self.ph if h[0] != PT_LOAD and h[5]]
        gaps = []
        for h in self.loads:
            cursor, end = h[2], h[2] + h[5]
            for start, stop in sorted(protected):
                if start >= end or stop <= cursor:
                    continue
                if cursor < start:
                    gaps.append({"offset": cursor, "va": h[3] + cursor - h[2],
                                 "size": start - cursor, "flags": h[1]})
                cursor = max(cursor, stop)
            if cursor < end:
                gaps.append({"offset": cursor, "va": h[3] + cursor - h[2],
                             "size": end - cursor, "flags": h[1]})
        return {
            "sha256": sha256(self.data), "size": len(self.data), "machine": self.e[2],
            "phoff": self.e[5], "phnum": self.e[10],
            "program_headers": [list(h) for h in self.ph],
            "sections": [{"name": n, "header": list(s)} for n, s in zip(self.names, self.sh)],
            "dynamic_entries": [list(d) for d in self.dynamic_entries],
            "rela_count": self.rela_size // RELA.size,
            "relative_count": self.relative_count, "rela_types": types,
            "load_memory_end": max(h[3] + h[6] for h in self.loads),
            "section_and_header_free_ranges_inside_load_filesz": gaps,
        }


@dataclass(frozen=True)
class Chunk:
    name: str
    data: bytes
    permission: str
    alignment: int = 8


@dataclass(frozen=True)
class Ref:
    chunk: str
    offset: int = 0


@dataclass(frozen=True)
class Relative:
    chunk: str
    offset: int
    target: Ref | int


@dataclass(frozen=True)
class Getter:
    """12-byte ADRP x0, ADD x0, RET in a new RX chunk."""
    chunk: str
    offset: int
    target: Ref | int


def a64_b(pc: int, target: int) -> bytes:
    delta = target - pc
    if (not 0 <= pc < (1 << 64) or not 0 <= target < (1 << 64)
            or pc % 4 or target % 4 or not -(1 << 27) <= delta < (1 << 27)):
        raise ValueError("A64 B requires aligned PCs and a signed 128 MiB displacement")
    return struct.pack("<I", 0x14000000 | ((delta >> 2) & 0x3FFFFFF))


def a64_getter(pc: int, target: int) -> bytes:
    pages = (target >> 12) - (pc >> 12)
    if (not 0 <= pc < (1 << 64) or not 0 <= target < (1 << 64)
            or pc % 4 or not -(1 << 20) <= pages < (1 << 20)):
        raise ValueError("A64 ADRP requires an aligned PC and a signed 4 GiB page displacement")
    imm = pages & 0x1FFFFF
    return struct.pack("<III", 0x90000000 | ((imm & 3) << 29) | ((imm >> 2) << 5),
                       0x91000000 | ((target & 0xFFF) << 10), 0xD65F03C0)


def a64_initializer(pc: int, table: int, count: int, original_init: int) -> bytes:
    """Initialize new RW pointers before tail-calling the original DT_INIT."""
    if not 0 <= count <= 0xFFFF or pc % 4 or original_init % 4:
        raise ValueError('initializer requires aligned A64 code and at most 65535 fixups')
    page, low, _ = struct.unpack('<III', a64_getter(pc + 12, table))
    words = [0x10000009, 0x580001EE, 0xCB0E0129,  # x9 = runtime PC - link PC.
             page | 10, low | (10 << 5) | 10,
             0x5280000B | (count << 5), 0x340000EB,
             0x28C1354C, 0x8B09018C, 0x8B0901AD, 0xF900018D,
             0x7100056B, 0x54FFFF61, 0x580000AE, 0x8B0901CE, 0xD61F01C0]
    return struct.pack('<16IQQ', *words, pc, original_init)


def _initializer_targets(elf: Elf, layout: dict) -> dict[int, int]:
    if layout.get('relative_initialization', 'dynamic') == 'dynamic':
        return {}
    if layout.get('relative_initialization') != 'dt_init_rva32' or elf.e[2] != 183:
        raise ValueError('unsupported pointer initialization strategy')
    code, table = layout['chunks'][INIT_CODE], layout['chunks'][INIT_FIXUPS]
    records, original_init = layout['relative_relocations'], layout['initializer']['original_init_va']
    if (code['size'] != INIT_CODE_SIZE or table['size'] != max(1, len(records)) * 8
            or code['permission'] != 'RX' or table['permission'] != 'R'
            or elf.tags.get(DT_INIT, (0, None))[1] != code['va']):
        raise ValueError('initializer allocation or DT_INIT mismatch')
    for position, flags in ((code, 5), (table, 4)):
        if (elf.file_offset(position['va'], position['size']) != position['offset']
                or not any(h[1] == flags and h[3] <= position['va']
                           and position['va'] + position['size'] <= h[3] + h[5] for h in elf.loads)):
            raise ValueError('initializer mapping/permission mismatch')
    expected = a64_initializer(code['va'], table['va'], len(records), original_init)
    if elf.data[code['offset']:code['offset'] + code['size']] != expected:
        raise ValueError('initializer instructions or original init target changed')
    targets, recipe = {}, bytearray()
    for record in records:
        chunk = layout['chunks'][record['chunk']]
        _range(record['offset'], 8, chunk['size'])
        va, target = chunk['va'] + record['offset'], record['target_va']
        if (chunk['permission'] != 'RW' or va != record['va'] or va % 8 or va in targets
                or not 0 <= va < 1 << 32 or not 0 <= target < 1 << 32 or not elf.mapped(target)
                or not any(h[1] == 6 and h[2] >= layout['input_size'] and h[3] <= va
                           and va + 8 <= h[3] + h[5]
                           and list(h) in layout['new_segments'] for h in elf.loads)):
            raise ValueError('invalid or duplicate new initializer slot/target')
        if struct.unpack_from('<Q', elf.data, elf.file_offset(va, 8))[0] != target:
            raise ValueError('new initializer pointer preimage mismatch')
        targets[va] = target
        recipe.extend(struct.pack('<II', va, target))
    if not records:
        recipe.extend(bytes(8))
    if elf.data[table['offset']:table['offset'] + table['size']] != recipe:
        raise ValueError('initializer recipe readback mismatch')
    return targets


def relative_targets(elf: Elf, layout: dict | None = None) -> dict[int, int]:
    """Read actual dynamic RELATIVEs and a verified compact initializer recipe."""
    result = {}
    for slot, kind, target in RELA.iter_unpack(elf.rela_bytes):
        if kind == elf.relative_type:
            if slot in result:
                raise ValueError('duplicate RELATIVE slot')
            result[slot] = target
    initialized = _initializer_targets(elf, layout) if layout is not None else {}
    for slot, target in initialized.items():
        if slot in result:
            raise ValueError('initializer overlaps a dynamic relocation')
        result[slot] = target
    return result


def extend(data: bytes, chunks: Sequence[Chunk], relatives: Sequence[Relative] = (),
           getters: Sequence[Getter] = (), *, initialize_relatives: bool = False) -> tuple[bytes, dict]:
    """Append storage; targets are explicit new Ref values or existing ELF VAs.

    No old pointer is inferred/rebased. For a copied table the caller must enumerate
    every old relocation affecting it, with deliberate targets for each new slot.
    """
    old = Elf(data)
    chunks, relatives, getters = tuple(chunks), tuple(relatives), tuple(getters)
    if initialize_relatives:
        if (old.e[2] != 183 or DT_INIT not in old.tags or not old.tags[DT_INIT][1]
                or sum(tag == DT_INIT for _, tag, _ in old.dynamic_entries) != 1
                or not any(h[1] == 5 and h[3] <= old.tags[DT_INIT][1] < h[3] + h[5]
                           for h in old.loads)
                or any(info & 0xFFFFFFFF == 1032 for _, info, _ in RELA.iter_unpack(old.rela_bytes))):
            raise ValueError('compact initialization requires one original A64 DT_INIT and no IRELATIVE')
        if len(relatives) > 0xFFFF:
            raise ValueError('compact initializer exceeds 65535 pointer slots')
        chunks += (Chunk(INIT_CODE, bytes(INIT_CODE_SIZE), 'RX', 4),
                   Chunk(INIT_FIXUPS, bytes(max(1, len(relatives)) * 8), 'R'))
    by_name = {}
    for c in chunks:
        if (not isinstance(c.name, str) or not c.name or c.name in by_name
                or c.permission not in PERMISSIONS or not isinstance(c.data, bytes) or not c.data):
            raise ValueError("chunks require unique names, nonempty bytes and R/RW/RX permissions")
        align(0, c.alignment)
        by_name[c.name] = c
    page = max(0x10000, *(h[7] for h in old.loads))
    if any(c.alignment > page for c in chunks):
        raise ValueError("chunk alignment exceeds segment alignment")
    permissions = [p for p in ("RX", "RW", "R") if p == "R" or any(c.permission == p for c in chunks)]
    originals = [h for h in old.ph if h[0] != PT_PHDR]
    phnum = 1 + len(originals) + len(permissions)
    # Keep glibc's initial program-header read bounded (ordinary dlopen DSOs only).
    if phnum * PH.size > 0x1000:
        raise ValueError("prototype limits the new program-header table to one 4 KiB page")
    phsize = phnum * PH.size
    segments, positions = [], {}
    cursor_off = align(len(data), page)
    cursor_va = align(max(h[3] + h[6] for h in old.loads), page)
    new_rela_size = old.rela_size + len(relatives) * RELA.size
    for permission in permissions:
        used = phsize if permission == "R" else 0
        for c in chunks:
            if c.permission == permission:
                used = align(used, c.alignment)
                positions[c.name] = {"offset": cursor_off + used, "va": cursor_va + used,
                                     "size": len(c.data), "permission": permission}
                used += len(c.data)
        if permission == "R":
            phoff, phva = cursor_off, cursor_va
            if initialize_relatives:
                rela_off, rela_va = old.rela_off, old.rela_va
            else:
                rela_relative = align(used, 8)
                rela_off, rela_va = cursor_off + rela_relative, cursor_va + rela_relative
                used = rela_relative + new_rela_size
        _range(cursor_va, used, 1 << 63)
        segments.append((PT_LOAD, PERMISSIONS[permission], cursor_off, cursor_va, cursor_va,
                         used, used, page))
        cursor_off, cursor_va = align(cursor_off + used, page), align(cursor_va + used, page)
    phdr = (PT_PHDR, 4, phoff, phva, phva, phsize, phsize, 8)
    program_headers = [phdr] + originals + segments
    result = bytearray(segments[-1][2] + segments[-1][5])
    result[:len(data)] = data
    for c in chunks:
        pos = positions[c.name]
        result[pos["offset"]:pos["offset"] + pos["size"]] = c.data

    def resolve(target):
        if isinstance(target, Ref):
            if target.chunk not in positions or not 0 <= target.offset < positions[target.chunk]["size"]:
                raise ValueError("target Ref is outside a declared chunk")
            return positions[target.chunk]["va"] + target.offset
        if type(target) is not int or not 0 <= target < (1 << 63) or not old.mapped(target):
            raise ValueError("integer targets must be existing mapped ELF VAs")
        return target

    occupied = []

    def slot(name, offset, size, permission, alignment):
        if name not in positions or positions[name]["permission"] != permission:
            raise ValueError("fixup chunk permission mismatch")
        p = positions[name]
        _range(offset, size, p["size"])
        va = p["va"] + offset
        if va % alignment or any(va < end and start < va + size for start, end in occupied):
            raise ValueError("unaligned or overlapping fixup slots")
        occupied.append((va, va + size))
        return p["offset"] + offset, va

    added_relas, relocation_manifest = [], []
    for r in relatives:
        off, va = slot(r.chunk, r.offset, 8, "RW", 8)
        target = resolve(r.target)
        # RELA overwrites the slot; keep a deterministic link-time VA in the file too.
        struct.pack_into("<Q", result, off, target)
        added_relas.append(RELA.pack(va, old.relative_type, target))
        relocation_manifest.append({"chunk": r.chunk, "offset": r.offset, "va": va, "target_va": target})
    getter_manifest = []
    if getters and old.e[2] != 183:
        raise ValueError("A64 getters require an AArch64 input")
    for g in getters:
        off, va = slot(g.chunk, g.offset, 12, "RX", 4)
        target = resolve(g.target)
        code = a64_getter(va, target)
        result[off:off + 12] = code
        getter_manifest.append({"chunk": g.chunk, "offset": g.offset, "va": va,
                                "target_va": target, "bytes": code.hex()})
    prefix_size = old.relative_count * RELA.size
    combined = old.rela_bytes
    if initialize_relatives:
        recipe = bytearray()
        for record in relocation_manifest:
            if record['va'] >= 1 << 32 or record['target_va'] >= 1 << 32:
                raise ValueError('compact fixups require link-time VAs below 4 GiB')
            recipe.extend(struct.pack('<II', record['va'], record['target_va']))
        table, code = positions[INIT_FIXUPS], positions[INIT_CODE]
        result[table['offset']:table['offset'] + table['size']] = recipe or bytes(8)
        result[code['offset']:code['offset'] + code['size']] = a64_initializer(
            code['va'], table['va'], len(relatives), old.tags[DT_INIT][1])
    else:
        combined = old.rela_bytes[:prefix_size] + b"".join(added_relas) + old.rela_bytes[prefix_size:]
        result[rela_off:rela_off + len(combined)] = combined
    for i, h in enumerate(program_headers):
        PH.pack_into(result, phoff + i * PH.size, *h)
    edits = []

    def change(off, new, reason):
        before = data[off:off + len(new)]
        result[off:off + len(new)] = new
        edits.append({"offset": off, "size": len(new), "reason": reason,
                      "before": before.hex(), "after": new.hex()})

    change(32, struct.pack("<Q", phoff), "e_phoff")
    change(56, struct.pack("<H", phnum), "e_phnum")
    if initialize_relatives:
        change(old.tags[DT_INIT][0] + 8, struct.pack('<Q', positions[INIT_CODE]['va']), f'dynamic:{DT_INIT:#x}')
    else:
        for tag, value in ((DT_RELA, rela_va), (DT_RELASZ, len(combined)),
                           (DT_RELACOUNT, old.relative_count + len(relatives))):
            change(old.tags[tag][0] + 8, struct.pack("<Q", value), f"dynamic:{tag:#x}")
        change(old.e[6] + old.rela_section * SH.size + 16,
               struct.pack("<QQQ", rela_va, rela_off, len(combined)), "RELA section address/offset/size")
    output = bytes(result)
    for pos in positions.values():
        pos["sha256"] = sha256(output[pos["offset"]:pos["offset"] + pos["size"]])
    manifest = {
        "format": "elf-storage-extension-v1", "output": "extended-private.so",
        "storage_prototype_only": True, "recording_verified": False,
        "loader_verified_for_this_input": False,
        "input_sha256": sha256(data), "output_sha256": sha256(output),
        "input_size": len(data), "output_size": len(output), "segment_alignment": page,
        "source_layout": old.summary(),
        "phoff": phoff, "phva": phva, "phnum": phnum,
        "rela_offset": rela_off, "rela_va": rela_va, "rela_size": len(combined),
        "relative_count": old.relative_count if initialize_relatives else old.relative_count + len(relatives),
        "new_segments": [list(h) for h in segments], "chunks": positions,
        "relative_relocations": relocation_manifest, "getters": getter_manifest,
        "original_metadata_whitelist": edits,
    }
    if initialize_relatives:
        manifest.update(format='elf-storage-extension-init-v1', relative_initialization='dt_init_rva32',
                        initializer={'original_init_va': old.tags[DT_INIT][1]})
    verify_extension(data, output, manifest)
    manifest["static_readback_verified"] = True
    return output, manifest


def verify_extension(original: bytes, output: bytes, manifest: dict) -> None:
    """Reparse bytes, check original content and relocation/PHDR readback."""
    old, new = Elf(original), Elf(output)
    if (sha256(original) != manifest["input_sha256"] or sha256(output) != manifest["output_sha256"]
            or len(original) != manifest["input_size"] or len(output) != manifest["output_size"]):
        raise ValueError("manifest hash/size readback mismatch")
    expected_whitelist = {(32, 8, "e_phoff"), (56, 2, "e_phnum")}
    compact = manifest.get('relative_initialization', 'dynamic') == 'dt_init_rva32'
    if compact:
        if (manifest['format'] != 'elf-storage-extension-init-v1' or old.e[2] != 183
                or manifest['initializer']['original_init_va'] != old.tags[DT_INIT][1]):
            raise ValueError('compact initializer source mismatch')
        expected_whitelist.add((old.tags[DT_INIT][0] + 8, 8, f'dynamic:{DT_INIT:#x}'))
    else:
        if manifest.get('relative_initialization', 'dynamic') != 'dynamic':
            raise ValueError('unsupported pointer initialization strategy')
        expected_whitelist.add((old.e[6] + old.rela_section * SH.size + 16, 24,
                                'RELA section address/offset/size'))
        expected_whitelist.update((old.tags[tag][0] + 8, 8, f"dynamic:{tag:#x}")
                                  for tag in (DT_RELA, DT_RELASZ, DT_RELACOUNT))
    declared = [(edit["offset"], edit["size"], edit["reason"])
                for edit in manifest["original_metadata_whitelist"]]
    if len(declared) != len(expected_whitelist) or set(declared) != expected_whitelist:
        raise ValueError("metadata whitelist must contain exactly the permitted ELF metadata edits")
    restored = bytearray(output[:len(original)])
    for edit in manifest["original_metadata_whitelist"]:
        off, size = edit["offset"], edit["size"]
        _range(off, size, len(original))
        if (original[off:off + size].hex() != edit["before"]
                or output[off:off + size].hex() != edit["after"]):
            raise ValueError("metadata whitelist readback mismatch")
        restored[off:off + size] = original[off:off + size]
    if restored != original:
        raise ValueError("unapproved change to original ELF bytes")
    original_nonphdr = [h for h in old.ph if h[0] != PT_PHDR]
    if new.ph[1:1 + len(original_nonphdr)] != original_nonphdr:
        raise ValueError("an original program header changed")
    if new.loads[:len(old.loads)] != old.loads:
        raise ValueError("an original LOAD mapping, permissions or BSS changed")
    extras = new.loads[len(old.loads):]
    if ([list(h) for h in extras] != manifest["new_segments"]
            or new.ph[1 + len(original_nonphdr):] != extras):
        raise ValueError("new LOAD manifest or complete program-header sequence mismatch")
    end = max(align(h[3] + h[6], manifest["segment_alignment"]) for h in old.loads)
    for h in extras:
        if h[3] < end or h[2] < len(original) or h[5] != h[6] or h[1] not in (4, 5, 6):
            raise ValueError("new LOAD overlaps old memory/BSS or has invalid permissions")
        end = align(h[3] + h[6], manifest["segment_alignment"])
    phdr = new.ph[0]
    if (new.e[5] != manifest["phoff"] or new.e[10] != manifest["phnum"]
            or new.rela_off != manifest["rela_offset"] or new.rela_va != manifest["rela_va"]
            or new.rela_size != manifest["rela_size"] or new.relative_count != manifest["relative_count"]):
        raise ValueError("program-header or dynamic relocation manifest mismatch")
    if (phdr[0] != PT_PHDR or phdr[1] != 4 or phdr[2] != new.e[5] or phdr[3] != manifest["phva"]
            or phdr[4] != phdr[3] or phdr[7] != 8
            or phdr[5:7] != (new.e[10] * PH.size,) * 2
            or new.file_offset(phdr[3], phdr[5]) != new.e[5]
            or not any(h[1] == 4 and h[3] <= phdr[3] and phdr[3] + phdr[5] <= h[3] + h[5]
                       for h in extras)):
        raise ValueError("new PT_PHDR is not wholly inside the new read-only mapping")
    for pos in manifest["chunks"].values():
        off, size, va = pos["offset"], pos["size"], pos["va"]
        if (new.file_offset(va, size) != off or size <= 0
                or sha256(output[off:off + size]) != pos["sha256"]
                or not any(h[1] == PERMISSIONS[pos["permission"]] and h[3] <= va
                           and va + size <= h[3] + h[5] for h in extras)):
            raise ValueError("new chunk content/mapping/permission readback mismatch")
    prefix = old.relative_count * RELA.size
    added_size = len(manifest["relative_relocations"]) * RELA.size
    if compact:
        if (new.rela_bytes != old.rela_bytes or new.rela_off != old.rela_off
                or new.rela_va != old.rela_va or new.relative_count != old.relative_count):
            raise ValueError('compact storage changed the original RELA table or tags')
        _initializer_targets(new, manifest)
    elif (new.rela_bytes[:prefix] != old.rela_bytes[:prefix]
          or new.rela_bytes[prefix + added_size:] != old.rela_bytes[prefix:]
          or new.relative_count != old.relative_count + added_size // RELA.size):
        raise ValueError("old RELA sequence or new RELACOUNT changed")
    for i, r in enumerate(manifest["relative_relocations"]):
        if not compact and RELA.unpack_from(new.rela_bytes, prefix + i * RELA.size) != (r["va"], new.relative_type, r["target_va"]):
            raise ValueError("new RELATIVE record readback mismatch")
        if struct.unpack_from("<Q", output, new.file_offset(r["va"], 8))[0] != r["target_va"]:
            raise ValueError("new pointer slot readback mismatch")
    for g in manifest["getters"]:
        off = new.file_offset(g["va"], 12)
        expected = a64_getter(g["va"], g["target_va"])
        if output[off:off + 12] != expected or g["bytes"] != expected.hex():
            raise ValueError("A64 getter readback mismatch")
