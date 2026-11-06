#!/usr/bin/env python3
"""Verify the canonical CP experiment using actual, bounded original Thumb code."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

TOOLS = Path(__file__).resolve().parents[2] / 'tools'
sys.path.insert(0, str(TOOLS))
from fx30_cp_cpu import CpCpu, CpExecutionError

SPEC = importlib.util.spec_from_file_location('patch_cp_opengate', TOOLS / 'patch-cp-opengate.py')
PATCH = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PATCH)


def verify(original, candidate):
    canonical, audit = PATCH.patch_bytes(original)
    PATCH.require(candidate == canonical, 'CP candidate is not the canonical eight-byte experiment')
    source = CpCpu(original)
    derived = CpCpu(candidate, expected_sha256=audit['output_sha256'])
    args = (0, 2, 0, 0)
    old = source.movie_mapper(*args)
    new = derived.movie_mapper(*args)
    blocked = derived.movie_mapper(*args, blocked_mode=0x5002)
    PATCH.require(old['mode_id'] == 0x880 and old['capability_queries'] == [0x880],
                  'original movie mapper did not choose 0880')
    PATCH.require(new['mode_id'] == 0x5002 and new['capability_queries'] == [0x5002],
                  'derived movie mapper did not query and choose 5002')
    PATCH.require(blocked['mode_id'] == 0x820 and blocked['capability_queries'] == [0x5002, 0x820],
                  'original blocked-mode rejection/fallback was not preserved')
    controls = []
    for control in ((0, 1, 0, 0), (0, 4, 0, 0), (0, 2, 0, 2), (0, 0, 0, 0)):
        before, after = source.movie_mapper(*control), derived.movie_mapper(*control)
        PATCH.require(before == after, f'unrelated mapper branch changed: {control}')
        controls.append(before)
    stages = [source.stage_mode(old['mode_id']), derived.stage_mode(new['mode_id'])]
    PATCH.require([s['controller_mode'] for s in stages] == [0x880, 0x5002]
                  and [s['index'] for s in stages] == [4, 19], 'mode staging mismatch')
    summary = []
    for stage in stages:
        descriptors = stage['descriptors']
        PATCH.require(len(descriptors) == 265 and stage['descriptor_write_count'] == 154,
                      'original patcher did not stage the complete descriptor list')
        summary.append({key: value for key, value in stage.items() if key != 'descriptors'} | {
            'ordered_descriptor_bytes_sha256': hashlib.sha256(b''.join(
                bytes.fromhex(row['raw']) for row in descriptors)).hexdigest()})
    changed = sum(a['raw'] != b['raw'] for a, b in zip(
        stages[0]['descriptors'], stages[1]['descriptors']))
    return {
        'profile': audit['profile'], 'source_sha256': audit['source_sha256'],
        'candidate_sha256': audit['output_sha256'], 'patch_bytes': 8,
        'evidence_type': 'bounded local original/derived Thumb function execution in Unicorn',
        'fixture': 'initialized controller, original vtable/mode table and read-only global slot; constructor/RTOS did not run',
        'mapper_original': old, 'mapper_derived': new, 'derived_original_fallback': blocked,
        'unchanged_control_branches': controls, 'staging': summary,
        'changed_staged_descriptors': changed,
        'mapper_to_staging': 'host explicitly passes the verified return value to the next original method; complete intervening CP callflow not executed',
        'source_geometry_record': {'mode': '0x5002', 'width': 3096, 'height': 2064,
                                   'continuous_full_field_verified': False},
        'cp_patch_cpu_verified': True, 'set_movie_format_to_mapper_executed': False,
        'cp_system_executed': False, 'continuous_readout_verified': False,
        'opengate_verified': False, 'capture_verified': False, 'recording_verified': False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.original.read_bytes(), args.candidate.read_bytes()), indent=2))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, CpExecutionError) as error:
        sys.exit(f'CP experiment verification failed: {error}')
