"""Generate portable integer transaction evidence using the Python reference."""
import json

from ailig import fixed_width_integer_conformance_0_3 as integers
from ailig.canonical import canonical_hash

OUTPUT = integers.ROOT / 'conformance/installed_integers_0_3.json'


def generate():
    vectors = integers.load_and_validate_fixed_width_integer_vectors_0_3()
    limits = integers.build_structured_linked_execution_limits_0_3(8, 400, 400, 2048, 2048)
    batches = []

    def add(source, cases, invalid=False):
        expected = {}
        for case in cases:
            entry = case['id']
            tx = integers.run_g_structured_transaction_0_3(source, 'integer.ailig', entry, [], limits)
            execution = tx['execution']
            if invalid:
                ok = tx['compilation']['status'] == 'failed' and execution['status'] == 'skipped'
            elif case.get('expected_status') == 'failed':
                ok = execution['status'] == 'failed' and execution['failure']['code'] == case['expected_failure']
            else:
                value = case.get('expected', case.get('value'))
                if isinstance(value, str):
                    value = int(value)
                actual = execution['receipt']['result']['value']
                ok = type(value) is type(actual) and value == actual
            if not ok:
                raise ValueError(entry)
            expected[entry] = canonical_hash(tx)
        batches.append(dict(source=source, expected=expected))

    for kind in vectors['types']:
        group = {key: [c for c in vectors[key] if c['type'] == kind] for key in ('valid', 'operations')}
        add(integers._valid_source(group), group['valid'] + group['operations'])
    for case in vectors['invalid']:
        add(integers._invalid_source(case), [case], True)
    return dict(schema='ailig.installed-integers/0.3', vectors_sha256=vectors['vectors_sha256'],
                limits=limits, batches=batches)


if __name__ == '__main__':
    OUTPUT.write_bytes((json.dumps(generate(), indent=2) + '\n').encode())
