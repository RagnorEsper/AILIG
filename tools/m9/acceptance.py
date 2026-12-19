"""Verify M9 evidence for the pinned experimental package pair, without network access."""
import json

from tools.m9.evidence import archived, read
from tools.m9.installed import assess
from tools.m9.portable import ROOT, LINUX, WINDOWS, bundle, require
from ailig.packaging.audit_distribution import check_report
from ailig.packaging.resources import compare

REVISION = 'a50f52f63a8a6570ceee6501fa8da46f82cfba58'
CANDIDATE = '91e90cf4d5094b92ea32bacbf65048bcc00cb46bdb7b0bfbe0a4b745382204ab'


def verify_build(root):
    candidate = read(root / 'candidate.json')
    check_report(candidate, 'ailig.package-candidate/0.1')
    require(candidate['report_sha256'] == CANDIDATE and candidate['source_revision'] == REVISION
            and candidate['release_ready'] is False and candidate['status'] == 'verified-unsigned',
            'wrong experimental candidate')
    for name, digest in candidate['evidence_sha256'].items():
        require(bundle._sha((root / name).read_bytes()) == digest, f'changed evidence: {name}')
    return candidate


def verify_host(target, report, digest):
    build = ROOT / 'build'
    baseline = read(build / ('ailig-installed-' + target) / 'installed.json')
    audit = read(build / ('ailig-audit-' + target) / 'audit.json')
    identity = report['installation']
    require(report['schema'] == 'ailig.external-conformance/0.1'
            and report['status'] == identity['status'] == 'passed'
            and identity['target'] == baseline['target'] == target
            and identity['source_revision'] == REVISION
            and identity['package_sha256'] == baseline['package_sha256'] == audit['package_sha256'] == digest,
            'package mismatch')
    require(report['smoke']['independence'] == audit['independence']
            and report['conformance'] == baseline['report'], 'external results differ from build')
    if target == LINUX:
        require(report['native']['abi'] == baseline['abi'], 'native ABI differs')
    else:
        require(report['native'] is None, 'unexpected native profile')
    coverage = assess(report['smoke'], report['conformance'], report['native'], target, REVISION)
    require(report['coverage'] == coverage, 'wrong coverage')
    return dict(package_sha256=digest, files=identity['files'], coverage=coverage,
                report_sha256=bundle._sha(bundle._json(report)))


def evaluate():
    candidate = verify_build(ROOT / 'build')
    hosts = {}
    for target in (LINUX, WINDOWS):
        report = read(ROOT / ('external-' + target + '.json'))
        digest = candidate['packages'][target]['sha256']
        hosts[target] = verify_host(target, report, digest)
        migration = read(ROOT / ('edited-linux.json' if target == LINUX else 'migration-windows-c1a7f35.json'))
        require(migration['packages'][1]['package_sha256'] == digest, 'migration package differs')
    resources = read(ROOT / 'resources.json')
    require(compare(*resources['profiles']) == resources['comparison']
            and resources['profiles'][1]['package_sha256'] == hosts[LINUX]['package_sha256'],
            'resource evidence differs')
    return dict(milestone='M9', scope='experimental installed toolchain', implementation_sha=REVISION,
                candidate_sha256=CANDIDATE, package_run=candidate['run_id'], hosts=hosts,
                portability=archived(), technical_status='passed', release_ready=False,
                pending=['publisher signature', 'public redistribution review'])


if __name__ == '__main__':
    result = evaluate()
    require(result == read(ROOT.parents[1] / 'AILIG_M9_ACCEPTANCE.json'), 'acceptance record differs')
    print(json.dumps(result, sort_keys=True, indent=2))
