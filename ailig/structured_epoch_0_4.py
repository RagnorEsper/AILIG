"""Experimental resumable pure loops: finite epochs, no total-lifetime fuel."""
from copy import deepcopy
import re

from ailig.result_value_0_3 import validate_typed_runtime_value_0_3
from ailig.structured_conditional_loop_0_4 import (
    build_structured_conditional_loop_plan_0_4,
    execute_structured_conditional_loop_plan_0_4,
    validate_structured_conditional_loop_plan_0_4,
)
from ailig.validator import ValidationError, canonical_bytes, canonical_hash


def fail(message):
    raise ValidationError('$.epoch', message)


def sealed(value, key):
    return {**value, key: canonical_hash(value)}


def validate_program(program):
    validate_structured_conditional_loop_plan_0_4(program)
    interface=program['module']['interface']
    if interface['profile'] not in {'pure','hosted','systems','freestanding'}: fail('unsupported epoch profile')
    descriptors={t['type_sha256']:t['type'] for t in interface['types']}
    if any(descriptors[f['type_sha256']]['effects'] or descriptors[f['type_sha256']]['abi']!='ailig' for f in interface['functions']): fail('epoch requires effect-free AILIG value functions')
    if program['max_iterations'] > 64: fail('epoch fuel exceeds 64')
    caps = {'max_call_depth':16,'max_operations':10000,'max_trace_entries':10000,
            'max_argument_bytes':65536,'max_live_value_bytes':65536}
    if any(program['limits'][key] > cap for key,cap in caps.items()): fail('epoch limits exceed policy')
    if program['limits']['max_trace_entries']*program['limits']['max_live_value_bytes']>1048576:
        fail('epoch trace/live product exceeds policy')
    if (2*program['max_iterations']+1)*program['limits']['max_operations']>1000000:
        fail('epoch operation product exceeds policy')
    if len(canonical_bytes(program)) > 1048576: fail('epoch program exceeds policy')
    validate_arguments(program,program['arguments'])
    return program


def validate_arguments(program, arguments):
    module=program['module']
    body=next(b for b in module['bodies'] if b['function']==program['step'])
    parameters=next(b for b in body['blocks'] if b['name']==body['entry_block'])['parameters']
    descriptors={d['type_sha256']:d['type'] for d in module['interface']['types']}
    if not isinstance(arguments,list) or len(arguments)!=len(parameters): fail('epoch arguments differ')
    if len(canonical_bytes(arguments))>65536: fail('epoch arguments exceed policy')
    for argument, parameter in zip(arguments,parameters,strict=True):
        if not isinstance(argument,dict) or set(argument)!={'type_sha256','value'} or argument['type_sha256']!=parameter['type_sha256']:
            fail('epoch argument type differs')
        validate_typed_runtime_value_0_3(argument['value'],descriptors[argument['type_sha256']])


def checkpoint(program, arguments, parent=None, terminal=False):
    validate_arguments(program,arguments)
    return sealed({'schema':'ailig.loop-checkpoint/0.4','program_sha256':program['plan_sha256'],
                   'arguments':deepcopy(arguments),'parent_checkpoint_sha256':parent,
                   'terminal':terminal,'read_only':True},'checkpoint_sha256')


def start(program):
    program=deepcopy(program)
    validate_program(program)
    return checkpoint(program,program['arguments'])


def validate_checkpoint(program, current, expected_sha256):
    validate_program(program)
    fields={'schema','program_sha256','arguments','parent_checkpoint_sha256','terminal','read_only','checkpoint_sha256'}
    if not isinstance(current,dict) or set(current)!=fields: fail('checkpoint members differ')
    if current['schema']!='ailig.loop-checkpoint/0.4' or current['read_only'] is not True or type(current['terminal']) is not bool:
        fail('unsupported checkpoint')
    if not isinstance(expected_sha256,str) or not re.fullmatch('[0-9a-f]{64}',expected_sha256): fail('checkpoint anchor required')
    if current['program_sha256']!=program['plan_sha256']: fail('foreign checkpoint program')
    unsigned={k:v for k,v in current.items() if k!='checkpoint_sha256'}
    if current['checkpoint_sha256']!=expected_sha256 or canonical_hash(unsigned)!=expected_sha256: fail('checkpoint identity mismatch')
    parent=current['parent_checkpoint_sha256']
    if parent is not None and (not isinstance(parent,str) or not re.fullmatch('[0-9a-f]{64}',parent)): fail('invalid checkpoint parent')
    if parent is None and (current['arguments']!=program['arguments'] or current['terminal']): fail('invalid initial checkpoint')
    validate_arguments(program,current['arguments'])
    return current


def execute_epoch(program, current, expected_sha256, cancel=False):
    program=deepcopy(program);current=deepcopy(current)
    validate_checkpoint(program,current,expected_sha256)
    if current['terminal']: fail('checkpoint is terminal')
    if type(cancel) is not bool: fail('cancel must be bool')
    if cancel:
        status='cancelled';arguments=current['arguments'];steps=0;execution=None
    else:
        plan=build_structured_conditional_loop_plan_0_4(program['module'],program['predicate'],program['step'],
            current['arguments'],program['state_index'],program['max_iterations'],program['limits'])
        outcome=execute_structured_conditional_loop_plan_0_4(plan)
        status='completed' if outcome['status']=='completed' else 'yielded'
        arguments=outcome['final_arguments'];steps=outcome['fuel_consumed'];execution=outcome['execution_sha256']
    following=checkpoint(program,arguments,expected_sha256,status!='yielded')
    return sealed({'schema':'ailig.loop-epoch-outcome/0.4','program_sha256':program['plan_sha256'],
                   'input_checkpoint_sha256':expected_sha256,'status':status,'steps':steps,
                   'loop_execution_sha256':execution,'checkpoint':following,'read_only':True},'epoch_sha256')
