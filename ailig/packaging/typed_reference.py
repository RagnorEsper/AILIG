"""Build installed structured transactions from the shared 0.3 type vectors."""
import json
from pathlib import Path

from ailig.canonical import canonical_hash
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from ailig.g_structured_transaction_0_3 import run_g_structured_transaction_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3

ROOT = Path(__file__).resolve().parents[1] / 'conformance'
OUTPUT = ROOT / 'installed_types_0_3.json'


def read(name):
    return json.loads((ROOT / (name + '_0_3.json')).read_bytes())


def function(params, result, expression):
    return ('ailig 0.3\nmodule typed.probe\nprofile pure\n'
            f'export fn main({params}) -> {result}\n  block entry({params})\n'
            f'    let result:{result} = {expression}\n    return result\nend\n')


def generate():
    limits = build_structured_linked_execution_limits_0_3(8, 400, 400, 2048, 2048)
    cases = {}

    def add(name, source, args, expected, entry='main', invalid=False):
        body = compile_g_structured_0_3(source)[1][entry]
        params = next(b for b in body['blocks'] if b['name'] == body['entry_block'])['parameters']
        args = [dict(type_sha256=p['type_sha256'], value=v) for p, v in zip(params, args, strict=True)]
        tx = run_g_structured_transaction_0_3(source, 'typed.ailig', entry, args, limits)
        execution = tx['execution']
        if invalid:
            valid = (execution['status'] == 'failed' and
                     execution['failure']['code'] == 'invalid_arguments')
        else:
            valid = (execution['status'] == 'succeeded' and
                     canonical_hash(execution['receipt']['result']['value']) == canonical_hash(expected))
        if not valid or name in cases:
            raise ValueError(f'{name}: {str(execution)[-430:]}')
        cases[name] = dict(source=source, arguments=args, entry=entry, digest=canonical_hash(tx))

    for case in read('pure_freeze')['cases']:
        # Adapt the bounded function body to an explicit structured entry block.
        header, body = case['source'].split('\n  let ', 1)
        params = header.split('main(')[1].split(')')[0].replace(', ', ',')
        source = header.replace(', ', ',') + f'\n  block entry({params})\n    let ' + body.replace(
            '\n  return ', '\n    return ')
        add(case['id'], source, case['arguments'], case['expected']['value'])

    algebra = read('algebraic_language')
    for case in algebra['cases']:
        add(case['id'], algebra['source'], [a['value'] for a in case['arguments']], case['expected'], case['entrypoint'])
    result = read('result_language')
    for case in result['cases']:
        add(case['id'], result['source'], [case['input']], case['input'], result['function'])

    types = dict(array='array<u64,3>', option='option<u64>', tuple='tuple<u64,string<8>>',
                 variant='variant<failed:string<8>,ready:u64>', record='record<count:u64,label:string<8>>')
    for group in ('valid', 'invalid'):
        for case in read('algebraic_values')[group]:
            kind = types[case['type']]
            source = (f'ailig 0.3\nmodule typed.probe\nprofile pure\nexport fn main(arg:{kind}) -> {kind}\n'
                      f'  block entry(arg:{kind})\n    return arg\nend\n')
            add(case['id'], source, [case['value']], case['value'], invalid=group == 'invalid')
        for case in read('result_values')[group]:
            add(case['id'], result['source'], [case['value']], case['value'], result['function'],
                invalid=group == 'invalid')

    chars = read('char_semantics')
    decode = function('n:u32', 'option<char>', 'char.from-u32 n')
    encode = function('c:char', 'u32', 'char.to-u32 c')
    for case in chars['valid']:
        add('encode-' + case['id'], encode, [case['value']], case['code_point'])
        add('decode-' + case['id'], decode, [case['code_point']], dict(case='some', value=case['value']))
    for n in chars['invalid_code_points']:
        add(f'invalid-scalar-{n}', decode, [n], dict(case='none'))
    for i, case in enumerate(chars['comparisons']):
        for op in ('eq', 'lt', 'le', 'gt', 'ge'):
            source = function('a:char,b:char', 'bool', f'char.{op} a b')
            add(f'compare-{i}-{op}', source, [case['left'], case['right']], case[op])
    return dict(schema='ailig.installed-types/0.3', limits=limits, cases=cases)


if __name__ == '__main__':
    OUTPUT.write_bytes((json.dumps(generate(), indent=2) + '\n').encode())
