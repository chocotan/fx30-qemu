"""Add HEVC30/25 normalization through the original exclusion rule engine."""
import struct
from fx30_elf import Chunk, Elf, Ref, Relative, RELA, sha256
from fx30_elf_edits import APPFW_SHA256

ROW = struct.Struct('<BBHii')
META = 0x31BBD50
RANGES = 0x31E92B8
NAMES = 0x411B7B0
TRIGGER = 0x3D57D00
TARGET = 0x3D64310
HS = 0xC2
QUALITY = 0x7E6
HS_VALUES = 0xF43
QUALITY_VALUES = 0x4245
# Existing streaming/standard normalization: keep every old operation and priority.
STANDARD_HEADERS = ((0x3DD8200, 1, 3, 2), (0x3DD78D0, 1, 2, 3),
                    (0x3DD78E0, 0, 3, 2), (0x3DD7060, 0, 2, 3))


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Reader:
    def __init__(self, original):
        require(sha256(original) == APPFW_SHA256, 'HEVC exclusion source identity mismatch')
        self.data = original
        self.elf = Elf(original)
        self.relatives = {a: v for a, kind, v in RELA.iter_unpack(self.elf.rela_bytes)
                          if kind == self.elf.relative_type}

    def raw(self, va, size):
        offset = self.elf.file_offset(va, size)
        return self.data[offset:offset + size]

    def pointer(self, va):
        value, = struct.unpack('<Q', self.raw(va, 8))
        require(self.relatives.get(va) == value, 'exclusion pointer missing its original RELATIVE')
        return value

    def header(self, va):
        pointer, count, padding = struct.unpack('<QII', self.raw(va, 16))
        require(padding == 0 and 0 < count < 100, 'unexpected exclusion header')
        require(self.pointer(va) == pointer, 'exclusion header pointer mismatch')
        return pointer, count


def prepare(original):
    r = Reader(original)
    require(struct.unpack('<II', r.raw(META + HS * 8, 8)) == (0, 0x39C), 'HS model/exclusion ID mismatch')
    require(struct.unpack('<II', r.raw(META + QUALITY * 8, 8)) == (0, 0x3A5), 'quality model/exclusion ID mismatch')
    require(struct.unpack('<III', r.raw(RANGES + HS * 12, 12)) == (HS_VALUES, HS_VALUES + 9, 0), 'HS rule domain mismatch')
    require(struct.unpack('<III', r.raw(RANGES + QUALITY * 12, 12)) == (QUALITY_VALUES, QUALITY_VALUES + 31, 0), 'quality rule domain mismatch')
    chunks, relatives = [], []
    for index, (header, priority, before, after) in enumerate(STANDARD_HEADERS):
        rows, count = r.header(header)
        payload = r.raw(rows, count * ROW.size)
        expected = (2, 3, 2, 3)[index]
        require(count == expected, 'unexpected standard rule count')
        for op, old_priority, padding, lhs, rhs in ROW.iter_unpack(payload):
            require(op == 0 and old_priority == priority and padding == 0 and
                    HS_VALUES <= lhs < HS_VALUES + 7 and HS_VALUES <= rhs < HS_VALUES + 7,
                    'standard rule preimage mismatch')
        payload += ROW.pack(0, priority, 0, HS_VALUES + before, HS_VALUES + after)
        chunks.append(Chunk('hevc_standard_rules_%d' % index, payload, 'R', 4))
    # The existing enum already has all 31 quality values. No metadata/domain growth.
    rules30 = ROW.pack(0, 0, 0, QUALITY_VALUES + 16, QUALITY_VALUES + 14)
    rules30 += ROW.pack(0, 0, 0, QUALITY_VALUES + 23, QUALITY_VALUES + 24)
    rules24 = ROW.pack(0, 0, 0, QUALITY_VALUES + 14, QUALITY_VALUES + 16)
    chunks += [Chunk('hevc_quality_normalization_30', rules30, 'R', 4),
               Chunk('hevc_quality_normalization_24', rules24, 'R', 4)]
    # States are the existing HS values, including INVALID/PRM_ALL, left untouched.
    payload = bytearray(10 * 8 + 2 * 16)
    struct.pack_into('<II', payload, 80 + 8, 2, 0)
    struct.pack_into('<II', payload, 96 + 8, 1, 0)
    chunks.append(Chunk('hevc_quality_normalization_states', bytes(payload), 'RW'))
    relatives += [Relative('hevc_quality_normalization_states', 2 * 8, Ref('hevc_quality_normalization_states', 80)),
                  Relative('hevc_quality_normalization_states', 3 * 8, Ref('hevc_quality_normalization_states', 80)),
                  Relative('hevc_quality_normalization_states', 4 * 8, Ref('hevc_quality_normalization_states', 96)),
                  Relative('hevc_quality_normalization_states', 80, Ref('hevc_quality_normalization_30')),
                  Relative('hevc_quality_normalization_states', 96, Ref('hevc_quality_normalization_24'))]
    chunks.append(Chunk('hevc_quality_normalization_island', struct.pack('<QII', 0, QUALITY, HS), 'RW'))
    relatives.append(Relative('hevc_quality_normalization_island', 0, Ref('hevc_quality_normalization_states')))
    for label, base, param in [('trigger', TRIGGER, HS), ('target', TARGET, QUALITY)]:
        pointer, count = r.header(base + param * 16)
        require(count == 8, 'unexpected HS/quality adjacency count')
        name = 'hevc_quality_normalization_' + label
        chunks.append(Chunk(name, bytes((count + 1) * 8), 'RW'))
        for index in range(count):
            island = r.pointer(pointer + index * 8)
            dst, src = struct.unpack('<II', r.raw(island + 8, 8))
            require((src if label == 'trigger' else dst) == param, 'exclusion adjacency owner mismatch')
            relatives.append(Relative(name, index * 8, island))
        relatives.append(Relative(name, count * 8, Ref('hevc_quality_normalization_island')))
    return chunks, relatives


def connect(original, layout):
    r = Reader(original)
    edits, retargets = [], {}
    for index, (header, _, _, _) in enumerate(STANDARD_HEADERS):
        _, count = r.header(header)
        retargets[header] = layout['chunks']['hevc_standard_rules_%d' % index]['va']
        edits.append(('HS30/25 standard normalization rule count', r.elf.file_offset(header + 8, 4), struct.pack('<I', count + 1)))
    for label, base, param in [('trigger', TRIGGER, HS), ('target', TARGET, QUALITY)]:
        header = base + param * 16
        _, count = r.header(header)
        retargets[header] = layout['chunks']['hevc_quality_normalization_' + label]['va']
        edits.append(('register HS quality normalization ' + label, r.elf.file_offset(header + 8, 4), struct.pack('<I', count + 1)))
    return edits, retargets


def verify(original, candidate, layout):
    old, new = Reader(original), Elf(candidate)
    def read(va, size):
        offset = new.file_offset(va, size)
        return candidate[offset:offset + size]
    for index, (header, priority, before, after) in enumerate(STANDARD_HEADERS):
        pointer, count = old.header(header)
        new_pointer, new_count = struct.unpack('<QI', read(header, 12))
        require(new_count == count + 1, 'standard normalization count readback')
        require(new_pointer == layout['chunks']['hevc_standard_rules_%d' % index]['va'], 'standard normalization pointer readback')
        require(read(new_pointer, count * ROW.size) == old.raw(pointer, count * ROW.size), 'old standard rules changed')
        require(read(new_pointer + count * ROW.size, ROW.size) == ROW.pack(0, priority, 0, HS_VALUES + before, HS_VALUES + after), 'new standard rule readback')
    for label, base, param in [('trigger', TRIGGER, HS), ('target', TARGET, QUALITY)]:
        pointer, count = old.header(base + param * 16)
        new_pointer, new_count = struct.unpack('<QI', read(base + param * 16, 12))
        require(new_count == count + 1 and new_pointer == layout['chunks']['hevc_quality_normalization_' + label]['va'], 'quality normalization adjacency readback')
        require(read(new_pointer, count * 8) == old.raw(pointer, count * 8), 'old adjacency entries changed')
    island = layout['chunks']['hevc_quality_normalization_island']['va']
    require(struct.unpack('<II', read(island + 8, 8)) == (QUALITY, HS), 'normalization island source/destination changed')
    return {'status': 'PASS', 'metadata_and_domains_unchanged': True,
            'standard_normalization_rules_added': 4, 'new_quality_normalization_islands': 1,
            'quality_30_mapping': {'16': 14, '23': 24}, 'quality_24_mapping': {'14': 16},
            'inhibition_not_cleared': True}
