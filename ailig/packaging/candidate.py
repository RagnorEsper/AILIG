"""Cross-check downloaded experimental packages and their CI evidence on Linux."""
import argparse
import json
from pathlib import Path
import re
import zipfile

from ailig.packaging import transitive, runtime_review
from ailig import toolchain_bundle_0_4 as bundle
from ailig.packaging.audit_distribution import check_report, inspect

LINUX = 'x86_64-unknown-linux-gnu'
WINDOWS = 'x86_64-pc-windows-msvc'
ROOT = Path(__file__).resolve().parents[2]
NOTICES = ('LICENSE', 'NOTICE', 'AUTHORS.md', 'THIRD_PARTY_NOTICES.md')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def decode(raw):
    return json.loads(raw, object_pairs_hook=bundle._unique_members)


def runtime_profile(target, imports):
    """Compare each executable against the checked-in M9 distribution snapshot."""
    require(target in (LINUX, WINDOWS), 'unknown runtime target')
    baseline = decode((ROOT / 'docs/m9' / (target + '.json')).read_bytes())
    expected = baseline['direct_imports']
    require(set(imports) == set(expected) == {*bundle.BINARIES, 'native-float-oracle'},
            'runtime executable set changed')
    for name, row in imports.items():
        require(row == expected[name], f'runtime imports or symbol version changed: {name}')
    return dict(baseline_revision=baseline['audit']['independence']['source_revision'],
                direct_imports=imports)


def notices(inventory, target, members):
    require(inventory['target'] == target and inventory['schema'] == 'ailig.cargo-third-party/0.1',
            'wrong dependency inventory')
    seen, texts = set(), set()
    for item in inventory['packages']:
        key = (item['name'], item['version'])
        require(key not in seen and item['texts'] and item['review_required'] is False,
                'duplicate or unreviewed dependency')
        seen.add(key)
        for text in item['texts']:
            name = text['path']
            require(name.startswith(f'licenses/{key[0]}-{key[1]}/') and name not in texts
                    and members.get(name) == text['sha256'], 'license text mismatch')
            texts.add(name)
    require(seen and texts == {n for n in members if n.startswith('licenses/')},
            'incomplete license inventory')
    return dict(packages=len(seen), texts=len(texts), runtime_review=inventory['runtime_review'])


def installed(data, target, revision, digest, campaign, members):
    report = data['report']
    require(data['target'] == target and data['package_sha256'] == digest
            and report['source_revision'] == revision and report['status'] == 'passed',
            'installed evidence identity mismatch')
    for key, count in [('integers', 181), ('types', 70), ('effects', 31),
                       ('memory', 45), ('expected_vectors', 28)]:
        require(report[key]['status'] == 'passed' and report[key]['cases'] == count,
                f'incomplete suite: {key}')
    require(len(set(report['effects']['checks'])) == 31 and report['memory']['rejected'] == 20,
            'incomplete effects or memory checks')
    check_report(campaign, 'ailig.native-float-campaign/0.4')
    require(campaign == report['native_campaign'] and campaign['source_revision'] == revision
            and campaign['platform'] == ('Linux' if target == LINUX else 'Windows')
            and campaign['cases'] == 11352 and campaign['python_rational'] == 'passed'
            and campaign['rust_rational'] == 'passed', 'native arithmetic evidence differs')
    if target == LINUX:
        abi = data['abi']
        require(report['shared'] == dict(cases=16, schedules=704, status='passed')
                and abi['calls'] == 4 and abi['aggregate_fixture']['calls'] == 33
                and abi['aggregate_fixture']['rejected'] == 6
                and abi['aggregate_fixture']['fixture_sha256'] == members['metadata/ailig_m3_aggregate_call.s'],
                'incomplete Linux ABI evidence')
        records = abi['compiled_records']
        require(set(records) == set('copy option none nested wrapped empty project calls chain'.split()),
                'missing compiled records')
        for mode, row in records.items():
            require(row['calls'] == 4 and row['source_sha256'] == members[f'examples/m9_record_{mode}.ailig'],
                    'record source differs')


def collect(root, revision, run_id, expected):
    require(re.fullmatch('[0-9a-f]{40}', revision) and run_id > 0, 'invalid build identity')
    files, packages = {}, {}

    def read(folder, name):
        path = root / folder / name
        require(path.is_file() and not path.is_symlink(), f'missing evidence: {name}')
        raw = path.read_bytes()
        files[f'{folder}/{name}'] = bundle._sha(raw)
        return decode(raw) if name.endswith('.json') else raw.decode().strip()

    for target in (LINUX, WINDOWS):
        folder = 'ailig-toolchain-' + target
        package = root / folder / f'ailig-0.1.0-local-{target}.zip'
        digest = expected[target]
        require(read(folder, package.name + '.sha256') == digest + '  ' + package.name,
                'checksum differs from build output')
        audit = read('ailig-audit-' + target, 'audit.json')
        require(audit['package_sha256'] == digest, 'audit digest mismatch')
        distribution = read('ailig-distribution-' + target, 'distribution.json')
        require(distribution == inspect(package, audit, revision, target), 'binary imports differ')
        with zipfile.ZipFile(package) as archive:
            manifest = decode(archive.read('manifest.json'))
            members = {item['path']: item['sha256'] for item in manifest['files']}
            require(manifest['version'] == '0.1.0-local', 'unexpected version')
            sources = {name: name for name in NOTICES}
            sources.update({'bundle.py': 'toolchain_bundle_0_4.py', 'metadata/Cargo.lock': 'validator-rs/Cargo.lock',
                            'metadata/Cargo.toml': 'validator-rs/Cargo.toml'})
            for name in ('graph_repairs_0_5.json', 'installed_integers_0_3.json', 'installed_memory_0_4.json',
                         'installed_types_0_3.json', 'soft_float_candidate_0_4.json', 'run_installed_0_4.py'):
                sources['conformance/' + name] = 'conformance/' + name
            if target == LINUX:
                for name in ('ailig_m3_aggregate_call.s', 'ailig_m3_target_abi_0_1.json'):
                    sources['metadata/' + name] = '../docs/fixtures/' + name
                for name in (ROOT / 'ailig/examples').glob('m9_record_*.ailig'):
                    sources['examples/' + name.name] = 'examples/' + name.name
            for member, source in sources.items():
                raw = (ROOT / 'ailig' / source).read_bytes()
                accepted = {bundle._sha(raw)}
                if target == WINDOWS and member in {'LICENSE', 'NOTICE', 'metadata/Cargo.lock', 'metadata/Cargo.toml'}:
                    accepted.add(bundle._sha(raw.replace(b'\n', b'\r\n')))
                require(members[member] in accepted,
                        f'checkout differs: {member}')
            inventory = decode(archive.read('metadata/third-party-cargo.json'))
            dependencies = notices(inventory, target, members)
        installed(read('ailig-installed-' + target, 'installed.json'), target, revision, digest,
                  read('ailig-native-float-' + target, 'native-float-report.json'), members)
        closure = read('ailig-installed-' + target, 'closure.json')
        require(all('metadata/rust/' + path in members for path in
                    ('COPYRIGHT-library.html', 'licenses/MIT.txt', 'licenses/Apache-2.0.txt')),
                'missing Rust notices')
        packages[target] = dict(sha256=digest, dependencies=dependencies,
                                closure=transitive.validate(
                                    closure,
                                    target, revision, digest, distribution['direct_imports']),
                                review=runtime_review.validate(
                                    read('ailig-installed-' + target, 'runtime.json'), closure, members),
                                runtime=runtime_profile(target, distribution['direct_imports']),
                                manifest_sha256=bundle._sha(bundle._json(manifest)))
        if target == LINUX:
            offline = read('ailig-linux-runtime', 'offline.json')
            check_report(offline, 'ailig.package-audit/0.1')
            require(offline['independence'] == audit['independence'] and offline['runs'] == 2
                    and offline['package_sha256'] == digest, 'offline audit mismatch')
            resources = read('ailig-linux-runtime', 'resources.json')
            require(resources['source_revision'] == revision and resources['package_sha256'] == digest
                    and set(resources['ledger']) == {'8', '32', '64'}, 'resource profile mismatch')
            image = read('ailig-linux-runtime', 'image.txt')
            require(re.fullmatch('python@sha256:[0-9a-f]{64}', image)
                    and 'image=' + image in (ROOT / '.github/workflows/ailig-toolchain-packages.yml').read_text(),
                    'offline image mismatch')
    result = dict(schema='ailig.package-candidate/0.1', source_revision=revision, run_id=run_id,
                  packages=packages, evidence_sha256=files, status='verified-unsigned',
                  release_ready=False)
    return dict(result, report_sha256=bundle._sha(bundle._json(result)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--run-id', required=True, type=int)
    parser.add_argument('--linux', required=True)
    parser.add_argument('--windows', required=True)
    args = parser.parse_args()
    result = collect(args.root, args.revision, args.run_id, {LINUX: args.linux, WINDOWS: args.windows})
    print(json.dumps(result, sort_keys=True, indent=2))
