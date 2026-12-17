"""Verify a detached Ed25519 signature over exact candidate JSON bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

from ailig.packaging.candidate import LINUX, WINDOWS, bundle, decode, require


def verify(report, signature, package, target, revision, public_key):
    require(re.fullmatch('[0-9a-f]{64}', public_key), 'expected raw Ed25519 key in hex')
    require(re.fullmatch('[0-9a-f]{40}', revision), 'expected full revision')
    require(len(signature) == 64, 'invalid signature length')
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        # SubjectPublicKeyInfo with a fixed Ed25519 algorithm identifier.
        (root / 'key').write_bytes(bytes.fromhex('302a300506032b6570032100' + public_key))
        (root / 'report').write_bytes(report)
        (root / 'sig').write_bytes(signature)
        result = subprocess.run(
            ['openssl', 'pkeyutl', '-verify', '-pubin', '-keyform', 'DER', '-inkey', 'key',
             '-rawin', '-in', 'report', '-sigfile', 'sig'],
            cwd=root, capture_output=True, timeout=15)
        require(result.returncode == 0, 'Ed25519 verification failed')
    data = decode(report)
    checksum = data.pop('report_sha256')
    require(checksum == bundle._sha(bundle._json(data)), 'invalid report checksum')
    require(data['schema'] == 'ailig.package-candidate/0.1'
            and data['source_revision'] == revision and data['release_ready'] is False
            and data['status'] == 'verified-unsigned'
            and set(data['packages']) == {LINUX, WINDOWS}
            and target in data['packages'], 'unexpected candidate or revision')
    digest = hashlib.sha256()
    with package.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    require(digest.hexdigest() == data['packages'][target]['sha256'], 'package mismatch')
    return dict(signature_verified=True, release_ready=False, source_revision=revision,
                target=target, package_sha256=digest.hexdigest(), public_key=public_key)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('report', 'signature', 'package'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--target', required=True, choices=(LINUX, WINDOWS))
    parser.add_argument('--revision', required=True)
    parser.add_argument('--public-key', required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.report.read_bytes(), args.signature.read_bytes(),
                                args.package, args.target, args.revision, args.public_key)))
    except (OSError, ValueError, TypeError, AttributeError, KeyError, subprocess.TimeoutExpired) as error:
        parser.error(str(error))
