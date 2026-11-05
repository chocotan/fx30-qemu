#!/usr/bin/env python3
"""Read-only inventory of fixed FX30 6.01 menu records and product filters.

Never loads or patches the ELF. Resource offsets are verified record streams,
not a general UXC directory decoder. Only the pinned original inputs are accepted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

from fx30_elf import Elf, RELA

SOURCE_SHA = '72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883'
REGISTRY, COUNT, OWNERS = 0x4806EC0, 0x1046, 0x308DEF0
PARENTS, PARENT_COUNT, COLUMN = 0x480FE10, 0x4B8, 7
TRUE_CALLBACK = 0x1E34708
RESOURCES = {
    'string_english.uxc': (0x1518, 2692, '204328c311f099208e6c43acdcef034bef98ce72daa40569611a61673b27817e'),
    'string_english_f.uxc': (0x5EB4, 7475, '7e1f78fc8722671c3252fee0636d3804e7fd6157064ea2e1ef5344052247995b'),
    'string_english_g.uxc': (0xB04, 1390, 'a4a15a548f7e0b79315a3fcb5dd8506dd2671c6366d62a6795b2b2ca1d222f4a'),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def text_stream(data, start):
    """Consume all pinned key + NUL UTF-8 + zero padding records to EOF."""
    require(data[:4] == b'uxc\x07' and 16 <= start < len(data) and start % 4 == 0, 'bad UXC stream')
    result = {}
    cursor = start
    while cursor < len(data):
        require(cursor + 4 <= len(data), 'truncated text key')
        key = struct.unpack_from('<I', data, cursor)[0]
        require(key >> 24 == 0x1E and key & 0xFFFFFF not in result, 'bad or duplicate text key')
        end = data.find(b'\0', cursor + 4)
        require(end >= 0, 'unterminated text')
        text = data[cursor + 4:end].decode('utf8')
        require(not any(ord(c) < 32 and c not in '\r\n\t' for c in text), 'control in text')
        next_cursor = (end + 4) & ~3
        require(next_cursor <= len(data) and not any(data[end:next_cursor]), 'bad text padding')
        result[key & 0xFFFFFF] = {'key': hex(key), 'offset': hex(cursor), 'text': text}
        cursor = next_cursor
    return result


def hidden(flags):
    require(len(flags) == 9 and all(v in (0, 1) for v in flags), 'not nine product booleans')
    return flags[COLUMN] == 0 and any(flags)


def inventory(data, directory):
    require(hashlib.sha256(data).hexdigest() == SOURCE_SHA, 'requires original FX30 6.01 appFw')
    elf = Elf(data)
    relocations = {slot: value for slot, info, value in RELA.iter_unpack(elf.rela_bytes)
                   if info == elf.relative_type and 0x4300000 <= slot < 0x4900000}

    def raw(va, size):
        off = elf.file_offset(va, size)
        return data[off:off + size]

    def u32(va):
        return struct.unpack('<I', raw(va, 4))[0]

    def pointer(slot, nullable=False):
        value = struct.unpack('<Q', raw(slot, 8))[0]
        if nullable and value == 0 and slot not in relocations:
            return 0
        require(relocations.get(slot) == value, 'raw/active RELATIVE mismatch at ' + hex(slot))
        return value

    def callback(slot):
        target = pointer(slot, nullable=True)
        executable = any(h[1] & 1 and h[3] <= target < h[3] + h[5] for h in elf.loads)
        return {'va': hex(target), 'executable': executable, 'constant_true': target == TRUE_CALLBACK}

    resources, inputs = {}, {}
    for name, (start, count, wanted) in RESOURCES.items():
        content = (directory / name).read_bytes()
        require(hashlib.sha256(content).hexdigest() == wanted, 'resource identity mismatch: ' + name)
        texts = text_stream(content, start)
        require(len(texts) == count, 'resource record count mismatch')
        require(not resources.keys() & texts.keys(), 'overlapping text namespaces')
        for record in texts.values():
            record['file'] = name
        resources.update(texts)
        inputs[name] = {'sha256': wanted, 'stream_start': hex(start), 'records': count}

    def label(key):
        return resources.get(key & 0xFFFFFF) if key >> 24 == 2 else None

    support = {pid: {'value': value, 'file_offset': hex(elf.file_offset(0x37E0888 + i * 8 + 4, 1))}
               for i, (pid, value) in enumerate(struct.iter_unpack('<II', raw(0x37E0888, 235 * 8)))}
    require(len(support) == 235 and support[0x666]['value'] == 0, 'product-map canary failed')
    parent_records = []
    for key in range(PARENT_COUNT):
        va = pointer(PARENTS + key * 8, nullable=True)
        if not va:
            parent_records.append(None)
            continue
        r = raw(va, 0x90)
        count = u32(va + 0x34)
        items = pointer(va + 0x38, nullable=True)
        flags = list(r[0x2B:0x34])
        require(all(v in (0, 1) for v in r[0x28:0x34]), 'non-boolean parent flags')
        parent_records.append({
            'owner': key, 'va': hex(va), 'file_offset': hex(elf.file_offset(va, 0x90)),
            'label': label(u32(va)), 'description': label(u32(va + 0xC)),
            'modal_raw': list(r[0x28:0x2A]), 'product_flags_raw': flags,
            'product_flag_start': '0x2b', 'product_hidden': bool(hidden(flags)),
            'column7_zero_raw': flags[COLUMN] == 0,
            'visibility_file_offset': hex(elf.file_offset(va + 0x32, 1)),
            'item_count': count, 'items_va': hex(items), 'parameter': u32(va + 0x44),
            'command': u32(va + 0x48), 'display_callback': callback(va + 0x50),
            'getter': callback(va + 0x58), 'setter': callback(va + 0x60),
            'command_callback': callback(va + 0x68), 'validity_callback': callback(va + 0x88),
        })
    references = {}
    for parent in parent_records:
        if not parent:
            continue
        first = int(parent['items_va'], 16)
        require(0 <= parent['item_count'] <= COUNT, 'invalid parent item count')
        if parent['item_count']:
            raw(first, parent['item_count'] * 0x98)
        for index in range(parent['item_count']):
            references.setdefault(first + index * 0x98, []).append(parent['owner'])
    records, subitems = [], {}
    for key in range(COUNT):
        va = pointer(REGISTRY + key * 8)
        r = raw(va, 0x98)
        require(u32(va) == key, 'registry ID mismatch')
        flags = list(r[0x1B:0x24])
        require(all(v in (0, 1) for v in r[0x18:0x24]), 'non-boolean primary flags')
        owner = u32(OWNERS + key * 4)
        parent = parent_records[owner] if owner < PARENT_COUNT else None
        first = int(parent['items_va'], 16) if parent else 0
        in_parent = bool(parent and first <= va < first + parent['item_count'] * 0x98 and (va - first) % 0x98 == 0)
        param = u32(va + 0x44)
        record = {
            'id': key, 'va': hex(va), 'file_offset': hex(elf.file_offset(va, 0x98)),
            'label': label(u32(va + 4)), 'description': label(u32(va + 0xC)),
            'owner': owner, 'owner_range_matches': in_parent,
            'referencing_parents': references.get(va, []),
            'product_open_referencing_parents': [p for p in references.get(va, [])
                                                 if parent_records[p]['product_flags_raw'][COLUMN]],
            'modal': list(r[0x18:0x1A]), 'product_flags': flags,
            'product_hidden': bool(hidden(flags)), 'visibility_file_offset': hex(elf.file_offset(va + 0x22, 1)),
            'display_callback': callback(va + 0x38), 'validity_callback': callback(va + 0x78),
            'model_value': u32(va + 0x40), 'parameter': param, 'command': u32(va + 0x48),
            'parameter_support_entry': support.get(param),
            'subitem_count': u32(va + 0x8C), 'subitems_va': hex(pointer(va + 0x90, nullable=True)),
        }
        records.append(record)
        count, subva = record['subitem_count'], int(record['subitems_va'], 16)
        if not count:
            require(subva == 0, 'zero-count subtable with pointer')
            continue
        require(0 < count < 512 and subva != 0, 'invalid subtable bounds')
        raw(subva, count * 0x50)
        for i in range(count):
            address = subva + i * 0x50
            if address in subitems:
                subitems[address]['parents'].append(key)
                continue
            child = raw(address, 0x50)
            require(all(v in (0, 1) for v in child[0xC:0x17]), 'non-boolean subitem flags')
            flags = list(child[0xE:0x17])
            subitems[address] = {
                'id': u32(address), 'parents': [key], 'va': hex(address),
                'file_offset': hex(elf.file_offset(address, 0x50)),
                'label': label(u32(address + 4)), 'description': label(u32(address + 8)),
                'modal': list(child[0xC:0xE]), 'product_flags': flags,
                'product_hidden': bool(hidden(flags)),
                'visibility_file_offset': hex(elf.file_offset(address + 0x15, 1)),
                'display_callback': callback(address + 0x28), 'validity_callback': callback(address + 0x30),
                'model_value': u32(address + 0x44), 'parameter': u32(address + 0x48),
                'command': u32(address + 0x4C),
            }
    # Same-model alternatives reject a whole-feature claim; they do not prove UI reachability.
    visible_values, visible_parents = {}, {}
    for record in records:
        if record['product_flags'][COLUMN] and record['product_open_referencing_parents']:
            visible_values.setdefault((record['parameter'], record['model_value']), []).append(record['id'])
    for parent in parent_records:
        if parent and parent['product_flags_raw'][COLUMN] and parent['parameter'] < 0x1520:
            visible_parents.setdefault(parent['parameter'], []).append(parent['owner'])
    for record in records:
        record['product_open_same_model_value_alternatives'] = [
            k for k in visible_values.get((record['parameter'], record['model_value']), [])
            if k != record['id'] and record['parameter'] < 0x1520]
    for parent in parent_records:
        if parent:
            parent['product_open_same_parameter_alternatives'] = [
                p for p in visible_parents.get(parent['parameter'], []) if p != parent['owner']]
    return {
        'source_sha256': SOURCE_SHA, 'product_column': COLUMN, 'resources': inputs,
        'scope': 'static registered 0x98 primary and 0x50 subitems, 0x90 parent views; direct product gates do not prove full UI reachability or function',
        'capture_verified': False, 'recording_verified': False, 'physical_device_operations': False,
        'counts': {'primary': len(records), 'primary_product_hidden': sum(r['product_hidden'] for r in records),
                   'parents': len(parent_records), 'parent_records': sum(p is not None for p in parent_records),
                   'parents_product_hidden': sum(p['product_hidden'] for p in parent_records if p),
                   'subitems': len(subitems),
                   'subitems_product_hidden': sum(r['product_hidden'] for r in subitems.values())},
        'product_parameter_support': support, 'parents': parent_records,
        'primary': records, 'subitems': list(subitems.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--appfw', type=Path, required=True)
    parser.add_argument('--resources', type=Path, required=True)
    args = parser.parse_args()
    result = inventory(args.appfw.read_bytes(), args.resources)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(json.dumps(result['counts']), file=sys.stderr)


if __name__ == '__main__':
    main()
