#!/usr/bin/env python3
"""Send one bounded request to this experiment's private original-menu driver."""
from pathlib import Path
import json
import socket
import sys

out = Path(__file__).resolve().parents[3] / 'runtime/analysis/menu-runs/movie-focus-context'
name, *arguments = sys.argv[1:]
known = {'MENU', 'FN', 'MODE', 'DELETE', 'ENTER', 'UP', 'DOWN', 'LEFT', 'RIGHT'}
assert all(arg in known or arg in ('--state', '--backup', '--quit', '--export-card') for arg in arguments)
request = {'name': name, 'keys': [arg for arg in arguments if arg in known],
           'state': '--state' in arguments or '--backup' in arguments,
           'backup': '--backup' in arguments, 'quit': '--quit' in arguments,
           'export_card': '--export-card' in arguments}
active = json.loads((out / 'active-menu.json').read_text())
with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
    client.settimeout(240 if request['export_card'] else 55)
    client.connect(active['socket'])
    client.sendall(json.dumps(request).encode() + b'\n')
    data = bytearray()
    while b'\n' not in data:
        part = client.recv(65536)
        if not part:
            raise RuntimeError('original-menu driver closed without a result')
        data.extend(part)
    result = json.loads(bytes(data))
assert all(event['rc'] == 0 for event in result['input'])
(out / 'last-menu-response.json').write_text(json.dumps(result, indent=2) + '\n')
summary = {'frame': result['frame'], 'input_events': len(result['input']), 'run': active['run']}
if 'card_export' in result:
    summary['card_export'] = result['card_export']
print(json.dumps(summary, indent=2))
