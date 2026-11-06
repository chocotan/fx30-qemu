"""Combine pinned FX30 HEVC30/25 v3 and four-speed burst v7 in an offline copy."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import tempfile

from fx30_elf import Elf, RELA, sha256
from fx30_elf_edits import APPFW_SHA256


def _load(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


burst = _load('patch-appfw-burst')
hevc = _load('patch-appfw-hevc30')
HEVC_SHA256 = '8f3960ef9d1171ca5f2bb5354db59dea6f8f76d807ea5b26598757f67509e50b'
HEVC_SIZE = 101963344
BURST_OFFSETS = (burst.PRODUCT_SUPPORT, burst.SPEED_PARAMETER_SUPPORT,
                 burst.VISIBILITY_SUPPORT, *burst.SPEED_VISIBILITY)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def patch_bytes(original, hevc_source):
    original, hevc_source = bytes(original), bytes(hevc_source)
    require(sha256(original) == APPFW_SHA256, 'combined original identity mismatch')
    require(sha256(hevc_source) == HEVC_SHA256 and len(hevc_source) == HEVC_SIZE,
            'combined HEVC input identity mismatch')
    canonical, hevc_audit = hevc.patch_bytes(original)
    require(canonical == hevc_source, 'HEVC input differs from canonical v3 rebuild')
    old, new = Elf(original), Elf(hevc_source)
    require(new.loads[:len(old.loads)] == old.loads, 'HEVC changed an original LOAD mapping')
    occupied = [(record['offset'], record['offset'] + len(bytes.fromhex(record['after'])))
                for record in hevc_audit['semantic_edits']]
    occupied += [(record['offset'], record['offset'] + record['size'])
                 for record in hevc_audit['storage']['original_metadata_whitelist']]
    whitelist = []
    for offset in BURST_OFFSETS:
        mappings = [load[3] + offset - load[2] for load in old.loads
                    if load[2] <= offset < load[2] + load[5]]
        require(len(mappings) == 1 and new.file_offset(mappings[0]) == offset,
                'burst byte FILE-to-VA mapping changed')
        require(not any(start <= offset < end for start, end in occupied),
                'burst byte overlaps a HEVC edit')
        require(original[offset] == hevc_source[offset] == 0, 'burst preimage changed in HEVC input')
        whitelist.append({'offset': offset, 'va': mappings[0], 'before': '00', 'after': '01'})
    for elf in (old, new):
        for slot, _, _ in RELA.iter_unpack(elf.rela_bytes):
            require(not any(slot <= entry['va'] < slot + 8 for entry in whitelist),
                    'a relocation overwrites a burst byte')
    candidate, burst_audit = burst.patch_bytes(hevc_source, expected_sha256=HEVC_SHA256)
    require(len(candidate) == HEVC_SIZE, 'combined output size changed')
    require(burst_audit['changed_file_offsets'] == [hex(offset) for offset in BURST_OFFSETS],
            'combined burst whitelist mismatch')
    restored = bytearray(candidate)
    for entry in whitelist:
        require(candidate[entry['offset']] == 1, 'combined burst readback mismatch')
        restored[entry['offset']] = 0
    require(restored == hevc_source and sha256(restored) == HEVC_SHA256,
            'seven-byte reversal does not restore the complete HEVC input')
    Elf(candidate)
    return candidate, {
        'profile': 'fx30-hevc30-v3-burst-v7',
        'source_sha256': sha256(original), 'hevc_source_sha256': HEVC_SHA256,
        'output_sha256': sha256(candidate), 'input_size': len(original), 'output_size': len(candidate),
        'burst_whitelist': whitelist, 'changed_file_offsets': burst_audit['changed_file_offsets'],
        'hevc_semantic_edit_count': len(hevc_audit['semantic_edits']),
        'hevc_canonical_rebuild_verified': True, 'seven_byte_reversal_verified': True,
        'original_load_mappings_preserved': True, 'relocation_overlap_checked': True,
        'hevc': hevc_audit, 'burst': burst_audit,
        'runtime_verified': False, 'capture_verified': False, 'recording_verified': False,
        'limitations': ['Offline verification does not prove the combined UI or real-camera loading.',
                        'HEVC encoder acceptance, sustained recording and decoded output remain unverified.'],
    }


def _write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + '.tmp.', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    require(path.read_bytes() == data, 'output readback mismatch')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', type=Path, required=True)
    parser.add_argument('--input', type=Path, required=True, help='the pinned HEVC v3 appFw.so')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    paths = [path for path in (args.original, args.input, args.output, args.manifest) if path is not None]
    for index, path in enumerate(paths):
        require(not path.is_symlink(), 'refusing a symlink path')
        for other in paths[:index]:
            require(path.resolve() != other.resolve(), 'paths alias each other')
            if path.exists() and other.exists():
                require(not path.samefile(other), 'paths are hardlink aliases')
    for path in (args.output, args.manifest):
        if path is not None and path.exists():
            require(path.is_file() and path.stat().st_nlink == 1, 'refusing a non-file or hardlink output')
    require(args.force or not args.output.exists(), 'output exists; use --force for a generated copy')
    candidate, audit = patch_bytes(args.original.read_bytes(), args.input.read_bytes())
    _write_atomic(args.output, candidate)
    require(sha256(args.original.read_bytes()) == APPFW_SHA256, 'original changed during build')
    require(sha256(args.input.read_bytes()) == HEVC_SHA256, 'HEVC input changed during build')
    if args.manifest:
        _write_atomic(args.manifest, (json.dumps(audit, indent=2, sort_keys=True) + '\n').encode('utf-8'))
    print(json.dumps({key: audit[key] for key in (
        'profile', 'source_sha256', 'hevc_source_sha256', 'output_sha256', 'output_size',
        'changed_file_offsets', 'hevc_semantic_edit_count', 'seven_byte_reversal_verified',
        'runtime_verified', 'capture_verified', 'recording_verified')}, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
