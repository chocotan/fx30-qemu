#!/usr/bin/env python3
"""Build an equal-length FX30 CP movie-mode experiment, never a flash package.

One movie mapper branch queries and returns existing mode 0x5002 instead of
0x0880. Original capability checking and fallback remain. There is no wire2
selector, AP/UI integration, CP-system boot, continuous-frame or recording claim.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

SOURCE_SHA256 = '2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247'
SOURCE_SIZE = 17220776
CP_BASE = 0x108000
PROFILE = 'fx30-cp-movie-5002-experiment-v1'
PATCH_VA = 0x46BD64
PATCH_OFFSET = PATCH_VA - CP_BASE
BEFORE = bytes.fromhex('4ff408614ff40866')
AFTER = bytes.fromhex('45f2020145f20206')
MAPPER_VA, MAPPER_SIZE = 0x46BC00, 0x1D4
MAPPER_SHA256 = '45aafd22ed34dd9a5098d8ecace59f421267cf69106778cb1b749004888e2396'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def patch_bytes(original):
    original = bytes(original)
    require(len(original) == SOURCE_SIZE and digest(original) == SOURCE_SHA256,
            'FX30 CP source identity mismatch')
    offset = MAPPER_VA - CP_BASE
    require(digest(original[offset:offset + MAPPER_SIZE]) == MAPPER_SHA256,
            'CP movie mapper source range mismatch')
    require(original[PATCH_OFFSET:PATCH_OFFSET + len(BEFORE)] == BEFORE,
            'CP movie mapper instruction preimage mismatch')
    candidate = original[:PATCH_OFFSET] + AFTER + original[PATCH_OFFSET + len(BEFORE):]
    require(len(candidate) == len(original)
            and candidate[:PATCH_OFFSET] == original[:PATCH_OFFSET]
            and candidate[PATCH_OFFSET + len(AFTER):] == original[PATCH_OFFSET + len(BEFORE):],
            'CP edits escaped the eight-byte whitelist')
    return candidate, {
        'profile': PROFILE, 'source_sha256': SOURCE_SHA256, 'output_sha256': digest(candidate),
        'input_size': len(original), 'output_size': len(candidate),
        'edits': [{'va': PATCH_VA, 'offset': PATCH_OFFSET, 'before': BEFORE.hex(),
                   'after': AFTER.hex(), 'query_register': 'r1', 'return_register': 'r6',
                   'old_mode': 0x880, 'new_mode': 0x5002}],
        'original_header_and_unlisted_bytes_preserved': True,
        'capability_query_and_fallback_preserved': True,
        'wire2_aware': False, 'ap_ui_integrated': False, 'cp_system_boot_verified': False,
        'cpu_execution_verified_by_builder': False, 'full_fov_continuous_verified': False,
        'opengate_verified': False, 'capture_verified': False, 'recording_verified': False,
        'limitations': [
            'This experimental movie branch changes for all callers reaching it, not only a new aspect value.',
            'The original capability query may reject 0x5002 and retain the original 0x0820 fallback.',
            'Mode 0x5002 has a 3096x2064 source record; full-field continuous frames remain unverified.',
            'No raw CP boot, physical sensor/ASIC, signed update or saved video is verified.'],
    }


def validate_paths(source, output=None, verify=None, manifest=None, force=False):
    require(source.is_file(), 'CP input must be a regular file')
    if output is not None:
        require(not output.is_symlink() and output.resolve() != source.resolve(),
                'refusing an output alias to the original')
        if output.exists():
            require(output.is_file(), 'CP output must be a regular file')
            require(not output.samefile(source), 'output is a hardlink to original')
            require(force, 'output exists; use --force for a derived copy')
    if manifest is not None:
        require(not manifest.is_symlink(), 'refusing a symlink manifest')
        require(not manifest.exists() or manifest.is_file(), 'manifest must be a regular file')
        for protected in (source, output, verify):
            if protected is not None:
                require(manifest.resolve() != protected.resolve(), 'manifest aliases firmware')
                if manifest.exists() and protected.exists():
                    require(not manifest.samefile(protected), 'manifest is a firmware hardlink')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--output', type=Path)
    action.add_argument('--verify', type=Path)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args(argv)
    validate_paths(args.input, args.output, args.verify, args.manifest, args.force)
    candidate, audit = patch_bytes(args.input.read_bytes())
    if args.verify is not None:
        require(args.verify.is_file() and args.verify.read_bytes() == candidate,
                'candidate differs from canonical CP experiment')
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
        require(args.output.read_bytes() == candidate, 'CP output readback mismatch')
    require(digest(args.input.read_bytes()) == SOURCE_SHA256, 'CP original changed during build')
    if args.manifest is not None:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(json.dumps(audit, indent=2, sort_keys=True) + '\n')
    print(json.dumps(audit, indent=2, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(f'CP experiment failed: {error}')
