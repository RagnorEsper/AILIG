"""Check the archived M9 cross-platform results without executing downloaded code."""
import json
from pathlib import Path

from tools.m9.portable import ROOT, bundle, compare_reports, require

# Canonical results from GitHub Actions run 50198741765.
RESULTS_SHA256 = 'f57618243db425e2128d63e6d741ccdfd49440154ade33c3e794a5aa23037c70'


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=bundle._unique_members)


def check(reports, summary):
    actual = compare_reports(reports)
    require(actual['results_sha256'] == RESULTS_SHA256, 'outcomes differ from recorded run')
    require(actual['artifacts'] == 16 and actual['executions'] == 64, 'wrong coverage')
    require(bundle._json(actual) == bundle._json(summary), 'comparison summary differs')
    return actual


def archived():
    reports = [read(ROOT / f'replay-{host}.json') for host in ('linux', 'windows')]
    return check(reports, read(ROOT / 'comparison.json'))


if __name__ == '__main__':
    print(json.dumps(archived(), sort_keys=True, indent=2))
