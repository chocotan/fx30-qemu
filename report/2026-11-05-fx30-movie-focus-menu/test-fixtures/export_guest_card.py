"""Export the original AP's virtual card, rejecting torn or incomplete serial data."""
from pathlib import Path
import base64
import gzip
import hashlib
import io
import re
import shutil

PREFIX = b'FX30_NATIVE_CARD_GZ64:'
COMMAND = (
    "LD_PRELOAD= /usr/bin/openssl dgst -sha256 /image_mmca; "
    "LD_PRELOAD= gzip -c /image_mmca | LD_PRELOAD= /usr/bin/openssl base64 | "
    "busybox sed 's/^/FX30_NATIVE_CARD_GZ64:/'; "
    "LD_PRELOAD= /usr/bin/openssl dgst -sha256 /image_mmca"
)


def decode_export(raw, expected_bytes=128 * 1024 * 1024):
    hashes = re.findall(rb'SHA(?:2-)?256\(/image_mmca\)= ([0-9a-f]{64})', raw)
    if len(hashes) != 2 or hashes[0] != hashes[1]:
        raise ValueError('virtual card changed during export or digest missing')
    rows = [re.sub(rb'\[\s*\d+\.\d+\] UDIF: cdev_ioctl\(\) Line 100: uipc: warning ret = -1022$', b'',
                   line[len(PREFIX):])
            for line in raw.splitlines() if line.startswith(PREFIX)]
    if not rows or any(not re.fullmatch(rb'[A-Za-z0-9+/]{1,64}={0,2}', row) for row in rows):
        raise ValueError('incomplete or interleaved card export')
    compressed = base64.b64decode(b''.join(rows), validate=True)
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
        data = stream.read(expected_bytes + 1)
    if len(data) != expected_bytes or hashlib.sha256(data).hexdigest().encode() != hashes[0]:
        raise ValueError('export size/digest mismatch')
    return data


def export_guest_card(vm, run, name):
    run = Path(run)
    if shutil.disk_usage(run).free < 256 * 1024 * 1024:
        raise ValueError('insufficient host space for virtual card export')
    output = run / (name + '-native-card.fat')
    if output.exists():
        raise ValueError('refusing to overwrite an existing card export')
    raw, rc = vm.run(COMMAND, timeout=180)
    (run / (name + '-native-card-export.log')).write_bytes(raw)
    if rc:
        raise ValueError('guest card export command failed')
    data = decode_export(raw)
    output.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    if hashlib.sha256(output.read_bytes()).hexdigest() != digest:
        raise ValueError('host card export readback mismatch')
    return {'path': str(output), 'bytes': len(data), 'sha256': digest,
            'source': 'original guest /image_mmca; unchanged before/after export',
            'capture_verified': False}


if __name__ == '__main__':
    import unittest

    class ExportTests(unittest.TestCase):
        def test_original_bytes_and_failure_cases(self):
            data = b'original AP data\0' * 32
            encoded = base64.b64encode(gzip.compress(data))
            digest = hashlib.sha256(data).hexdigest().encode()
            raw = b'SHA256(/image_mmca)= ' + digest + b'\n' + PREFIX + encoded + b'\n'
            raw += b'SHA256(/image_mmca)= ' + digest + b'\n'
            self.assertEqual(decode_export(raw, len(data)), data)
            self.assertEqual(decode_export(raw.replace(b'SHA256(', b'SHA2-256('), len(data)), data)
            warning = b'[ 1147.910214] UDIF: cdev_ioctl() Line 100: uipc: warning ret = -1022'
            self.assertEqual(decode_export(raw.replace(encoded, encoded + warning), len(data)), data)
            with self.assertRaises(ValueError):
                decode_export(raw.replace(encoded, encoded + b'UNKNOWN OUTPUT'), len(data))
            for bad in (raw.replace(encoded, encoded[:-4]), raw.replace(PREFIX, b'OTHER:'),
                        raw.replace(digest, b'0' * 64, 1), raw.replace(encoded, b'bad!'),
                        raw.replace(encoded, encoded + encoded)):
                with self.assertRaises((ValueError, EOFError, OSError)):
                    decode_export(bad, len(data))
            with self.assertRaises(ValueError):
                decode_export(raw, len(data) + 1)

    unittest.main()
