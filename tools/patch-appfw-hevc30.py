"""Build the pinned FX30 ordinary XAVC HS 4K 30p/25p derived application."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

import fx30_hevc_menu as menu
import fx30_hevc_quality as quality
import fx30_hevc_exclusion as exclusion
import fx30_hevc_consumers as consumers
import fx30_hevc_matching as matching
from fx30_elf import Elf, extend, verify_extension, sha256
from fx30_elf_edits import APPFW_SHA256, apply_existing


def require(condition, message):
    if not condition:
        raise ValueError(message)


def patch_bytes(original, *, compact=False):
    original = bytes(original)
    require(sha256(original) == APPFW_SHA256, 'FX30 HEVC source identity mismatch')
    extra_registry = [(key, 0x2A, ref) for key, ref in quality.registration_rows.items()]
    chunks, relatives = menu.prepare(original, extra_registry=extra_registry)
    for component in (quality, exclusion, consumers, matching):
        added_chunks, added_relatives = component.prepare(original)
        chunks += added_chunks
        relatives += added_relatives
    stored, storage = extend(original, chunks, relatives, initialize_relatives=compact)
    new_ids = {2: menu.NEW_IDS[0], 3: menu.NEW_IDS[1]}
    edits, retargets = [], {}
    for component in (menu, quality, exclusion, consumers, matching):
        result = component.connect(original, storage, new_ids) if component is consumers else component.connect(original, storage)
        changes, pointers = result
        require(not set(retargets) & set(pointers), 'HEVC components retarget the same pointer')
        edits.extend(changes)
        retargets.update(pointers)
    candidate, records = apply_existing(original, stored, storage, edits, retargets)
    restored = bytearray(candidate)
    for record in records:
        offset = record['offset']
        before, after = bytes.fromhex(record['before']), bytes.fromhex(record['after'])
        require(candidate[offset:offset + len(after)] == after, 'HEVC semantic readback mismatch')
        restored[offset:offset + len(before)] = before
    verify_extension(original, bytes(restored), storage)
    Elf(candidate)
    checks = {
        'menu': menu.verify(original, candidate, storage, extra_registry=extra_registry),
        'quality': quality.verify(original, candidate, storage),
        'exclusion': exclusion.verify(original, candidate, storage),
        'consumers': consumers.verify(original, candidate, storage, new_ids),
        'matching': matching.verify(original, candidate, storage),
    }
    return candidate, {
        'profile': ('fx30-hevc30-menu-model-v4-compact-init' if compact else
                    'fx30-hevc30-menu-model-v3-quality-route'),
        'source_sha256': sha256(original), 'output_sha256': sha256(candidate),
        'input_size': len(original), 'output_size': len(candidate),
        'frame_rates': {'2': '30000/1001', '3': '25'},
        'quality_models': {'2': [14, 17, 24, 27], '3': [14, 17, 24, 27],
                           '4': [16, 17, 23, 24, 27]},
        'semantic_edits': records, 'storage': storage, 'static_checks': checks,
        'original_preserved': True, 'runtime_verified': False,
        'capture_verified': False, 'recording_verified': False,
        'limitations': ['Offline construction does not prove native UI selection.',
                        'Actual CMOS, sustained HEVC encoding and MP4 decoding require separate evidence.',
                        'No real camera, physical SD or signed firmware package.'],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--output', type=Path)
    action.add_argument('--verify', type=Path)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--compact', action='store_true',
                        help='reuse the original RELA table; initialize only new pointers through DT_INIT')
    args = parser.parse_args()
    if args.output:
        require(not args.output.is_symlink() and args.input.resolve() != args.output.resolve(),
                'refusing an output alias to the original')
        require(args.force or not args.output.exists(), 'output exists; use --force for a derived copy')
        if args.output.exists():
            require(not args.output.samefile(args.input), 'output is a hardlink to original')
    if args.manifest:
        require(not args.manifest.is_symlink(), 'refusing a symlink manifest')
        for protected in (args.input, args.output, args.verify):
            if protected:
                require(args.manifest.resolve() != protected.resolve(), 'manifest aliases firmware')
                if args.manifest.exists() and protected.exists():
                    require(not args.manifest.samefile(protected), 'manifest is a firmware hardlink')
    source = args.input.read_bytes()
    candidate, audit = patch_bytes(source, compact=args.compact)
    if args.verify:
        require(args.verify.read_bytes() == candidate, 'candidate differs from the canonical HEVC image')
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=args.output.name + '.tmp.', dir=args.output.parent)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(candidate)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, args.output)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise
        require(args.output.read_bytes() == candidate, 'HEVC output readback mismatch')
    require(hashlib.sha256(args.input.read_bytes()).hexdigest() == audit['source_sha256'],
            'HEVC original changed during build')
    if args.manifest:
        args.manifest.write_text(json.dumps(audit, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'profile': audit['profile'], 'sha256': audit['output_sha256'],
                      'size': len(candidate), 'semantic_edits': len(audit['semantic_edits']),
                      'checks': {key: value['status'] for key, value in audit['static_checks'].items()},
                      'runtime_verified': False, 'recording_verified': False}, indent=2))


if __name__ == '__main__':
    main()
